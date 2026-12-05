import os

import requests
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from ia.exceptions import IACallProblemError
from ia.serializers import IAChatSerializer
from ia.services.tools import (
    retrieve_chat_history,
    retrieve_comments_information,
    tool_goals_information,
)

load_dotenv()

class InsightOutput(BaseModel):
    analise_progresso: str = Field(
        description="Análise direta das metas atuais, progressos e likes, sem detalhar cada tarefa."
    )
    metas_sugeridas: list[str] = Field(
        min_length=3,
        max_length=3,
        description="Exatamente 3 novas metas complementares às atuais do usuário."
    )

class IAAnalyzes:
    
    def analize_user_goals(self, user_id):
        try:
            llm = ChatOpenAI(
                model="recursive/flint-v1.1:free",
                api_key=os.getenv("OPEN_ROUTER_KEY"),
                base_url="https://openrouter.ai/api/v1",
                temperature=0.4,
            )
            
            tools = [tool_goals_information]
            
            
            system_prompt = """
            Você é um assistente de metas que deve usar as informações a seguir e devolver
            uma analise das metas, progressos e likes. Faça uma análise direta, não é necessário
            descrever as tarefas de cada meta, você pode simplesmenta falar qual é a meta, progresso
            e likes. Basaedo nas metas atuais você deve sugerir 3 metas que complementam as atuais para ajudar o usuário.
            O id do usuário é {user_id}
            """
            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt=system_prompt.format(user_id=user_id),
                response_format=InsightOutput
            )
            
            resposta = agent.invoke({
                "messages": [
                    ("user", f"Analise as minhas metas atuais. Meu user_id é {user_id}.")
                ]
            })

            structured_data: InsightOutput = resposta["structured_response"]
            content = structured_data.model_dump()

            status = 200
        except IACallProblemError:
            content = "Error calling OpenRouter API, try again later."
            status = 400

        return content, status
    
    def ai_chat(self, user_id, user_message):
        try:
            
            serializer_class = IAChatSerializer
            serializer = serializer_class(data={"user": user_id, "role": "HUMAN", "message": user_message})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            llm = ChatOpenAI(
                model="recursive/flint-v1.1:free",
                api_key=os.getenv("OPEN_ROUTER_KEY"),
                base_url="https://openrouter.ai/api/v1",
                temperature=0.4,
            )
            
            tools = [retrieve_chat_history, retrieve_comments_information, tool_goals_information]
            
            system_prompt = """
            Você é um assistente de metas que deve usar as ferramentas disponíveis
            para responder as perguntas do usuário. Tente sempre motivar o
            usuário a se manter focado e cumprir suas metas, mas não seja exagerado.
            Caso julgue necessário você pode carregar mais mensagens da converas. 
            Se por acaso você não tiver ferramentas para responder a pergunta não 
            invente respostas, apenas diga que não consegue responder a pergunta do
            usuário. Isso é um chat, ou seja, caso não exista uma pergunta continue a
            conversa normalmente
            O id do usuário é {user_id}
            """
            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt=system_prompt.format(user_id=user_id),
            )
            
            resposta = agent.invoke({
                "messages": [
                    ("user", user_message)
                ]
            })

            final_message = resposta["messages"][-1]
            if not isinstance(final_message, AIMessage) or not isinstance(final_message.content, str):
                raise ValueError("O agente não retornou uma resposta em texto.")

            ai_message = final_message.content
            content = {"resposta": ai_message}
            
            serializer = serializer_class(data={"user": user_id, "role": "AI", "message": ai_message})
            serializer.is_valid(raise_exception=True)
            serializer.save()

            status = 200
        except IACallProblemError:
            content = "Error calling OpenRouter API, try again later."
            status = 400

        return content, status
    
def list_free_models_openrouter():
    try:
        results = requests.get(
            url="https://openrouter.ai/api/v1/models",
            params={"q": "free", "output_modalities": "text"},
            headers={
                "Authorization": f"Bearer {os.getenv("OPEN_ROUTER_KEY")}"
            }
        )
        modelos = {item.get("id"): {
            'name': item.get("name"),
            'description': item.get("description"),
            'input_modalities': item.get("architecture", {}).get("input_modalities", []),
            'output_modalities': item.get("architecture", {}).get("output_modalities", [])
        } for item in results.json()['data']}
        
        results = modelos
        status = 200

    except IACallProblemError:
        results = {"erro": "Error calling OpenRouter API, try again later."}
        status = 400
            
    return results, status
        
            