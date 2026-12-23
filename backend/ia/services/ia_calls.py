import json
import os

import httpx
import openai
import requests
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ToolCallLimitMiddleware
from langchain_core.messages import AIMessage
from langchain_core.utils.uuid import uuid7
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field

from ia.serializers import IAChatSerializer
from ia.services.tools import (
    UserContext,
    retrieve_chat_history,
    retrieve_comments_information,
    tool_goals_information,
)

load_dotenv()

def criar_llm(model):
    return ChatOpenAI(
        model=model,
        api_key=os.getenv("OPEN_ROUTER_KEY"),
        base_url="https://openrouter.ai/api/v1",
        temperature=0.4,
    )
    
limite_ferramenta = ToolCallLimitMiddleware(
    run_limit=4,
    thread_limit=5,
    exit_behavior="continue"
)

class InsightOutput(BaseModel):
    progress_analyses: str = Field(
        description="Directly analyses from current goals, progress and likes without details each task"
    )
    suggested_goals: list[str] = Field(
        min_length=3,
        max_length=3,
        description="Exactly 3 complementary goals to current goals"
        "Exatamente 3 novas metas complementares às atuais do usuário."
    )
    
class IAAnalyzes:
    
    def analize_user_goals(self, user_id, model):
        self.validate_model(model=model)
        try:
            llm = criar_llm(model=model)
            
            tools = [tool_goals_information]
            
            system_prompt = """
            Você é um assistente de metas que deve usar as informações a seguir e devolver
            uma analise das metas, progressos e likes. Faça uma análise direta, não é necessário
            descrever as tarefas de cada meta, você pode simplesmenta falar qual é a meta, progresso
            e likes. Basaedo nas metas atuais você deve sugerir 3 metas que complementam as atuais para ajudar o usuário.
            Sempre use as ferramentas disponíveis antes de gerar os insights.
            """
            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt=system_prompt,
                response_format=InsightOutput,
                context_schema=UserContext,
                middleware=[limite_ferramenta]
            )
            
            resposta = agent.invoke({
                "messages": [
                    ("user", f"Analise as minhas metas atuais. Meu user_id é {user_id}.")
                ]
            }, context=UserContext(user_id=user_id))

            structured_data: InsightOutput = resposta["structured_response"]
            content = structured_data.model_dump()

            status = 200
        except (openai.OpenAIError, httpx.HTTPError):
            content = "Erro ao chamar a IA, tente novamente."
            status = 502

        return content, status
    
    def ai_chat(self, user_id, user_message, model):
        self.validate_model(model=model)
        try:
            
            serializer_class = IAChatSerializer
            serializer = serializer_class(data={"user": user_id, "role": "HUMAN", "message": user_message})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            llm = criar_llm(model=model)
            
            tools = [retrieve_chat_history, retrieve_comments_information, tool_goals_information]
            
            limite_ferramenta = ToolCallLimitMiddleware(
                tool_name="tool_goals_information",
                run_limit=2,
                thread_limit=5,
                exit_behavior="continue"
            )
            
            system_prompt = """
            You are a helpful assistant that needs to use the available
            tools to respond user questions. Always try to motivate the user
            to stay focus and accomplish the goals, but dont be exaggerated.
            If you judge as necessary you can load previous conversation messages.
            If you dont have the necessary tools to respond the questions dont make up
            information, just say that you are not able to respond. This is a chat,
            in other words, if there is no question, continue the conversation normally.
            """
            
            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt=system_prompt,
                context_schema=UserContext,
                middleware=[limite_ferramenta]
            )
            
            resposta = agent.invoke({
                "messages": [
                    ("user", user_message)
                ]
            }, context=UserContext(user_id=user_id))

            final_message = resposta["messages"][-1]
            if not isinstance(final_message, AIMessage) or not isinstance(final_message.content, str):
                raise ValueError("The agent didn't respond correctly.")

            ai_message = final_message.content
            content = {"resposta": ai_message}
            
            serializer = serializer_class(data={"user": user_id, "role": "AI", "message": ai_message})
            serializer.is_valid(raise_exception=True)
            serializer.save()

            status = 200
        except (openai.OpenAIError, httpx.HTTPError):
            content = "Error calling OpenRouter API, try again later."
            status = 400

        return content, status
    
    def ai_chat_stream(self, user_id, user_message, model):
        self.validate_model(model=model)
        try:
            
            serializer_class = IAChatSerializer
            serializer = serializer_class(data={"user": user_id, "role": "HUMAN", "message": user_message})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            llm = criar_llm(model=model)
            
            tools = [retrieve_chat_history, retrieve_comments_information, tool_goals_information]
            
            system_prompt = """
            You are a helpful assistant that needs to use the available
            tools to respond user questions. Always try to motivate the user
            to stay focus and accomplish the goals, but dont be exaggerated.
            If you judge as necessary you can load previous conversation messages.
            If you dont have the necessary tools to respond the questions dont make up
            information, just say that you are not able to respond. This is a chat,
            in other words, if there is no question, continue the conversation normally.
            """
            
            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt=system_prompt,
                checkpointer=InMemorySaver(),
                context_schema=UserContext,
                middleware=[limite_ferramenta]
            )
            
            config = {"configurable": {"thread_id": str(uuid7())}}
            
            stream = agent.stream_events(
                {
                    "messages": [
                        ("user", user_message)
                    ]
                },
                config=config,
                version="v3",
                context=UserContext(user_id=user_id)
            )
            
            for kind, item in stream.interleave("messages", "tool_calls"):
                if kind == "messages":
                    for token in item.text:
                        yield json.dumps({'type': 'text', 'detail': token}) + "\n"
                elif kind == "tool_calls":
                    yield json.dumps({'type': 'tool', 'detail': f'{item.tool_name}'}) + "\n"
                    
            final_state = stream.output
            final_message = final_state["messages"][-1]

            if not isinstance(final_message, AIMessage):
                raise ValueError("The agent didn't respond correctly.")

            if isinstance(final_message.content, str):
                ai_message = final_message.content
            else:
                ai_message = "".join(
                    block["text"]
                    for block in final_message.content
                    if isinstance(block, dict) and block.get("type") == "text"
                )
            
            serializer = serializer_class(data={"user": user_id, "role": "AI", "message": ai_message})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            yield json.dumps({"type": "done", "detail": ai_message}) + "\n"
            
        except (openai.OpenAIError, httpx.HTTPError) as exc:
            yield json.dumps({"type": "error", "detail": str(exc)}, ensure_ascii=False) + "\n"
    
    def validate_model(self, model) -> None:
        results, status = list_free_models_openrouter()
        if status == 400:
            raise ValueError({"detail": "Something went wrong calling the free models list."})
            
        if model not in results:
            raise ValueError({"detail": "The model selected is not on the list"})
        
        
    
def list_free_models_openrouter():
    try:
        results = requests.get(
            url="https://openrouter.ai/api/v1/models",
            params={"q": "free", "output_modalities": "text", "supported_parameters": "tools",},
            headers={
                "Authorization": f"Bearer {os.getenv("OPEN_ROUTER_KEY")}"
            },
            timeout=10
        )
        results.raise_for_status()
        modelos = {item.get("id"): {
                'name': item.get("name"),
                'description': item.get("description"),
                'input_modalities': item.get("architecture", {}).get("input_modalities", []),
                'output_modalities': item.get("architecture", {}).get("output_modalities", [])
            } 
            for item in results.json()['data']     if item["id"].endswith(":free")
            and "tools" in item.get("supported_parameters", [])
        }
        
        results = modelos
        status = 200

    except (requests.RequestException, KeyError, ValueError):
        results = {"erro": "Error calling OpenRouter API, try again later."}
        status = 400
            
    return results, status
        
            