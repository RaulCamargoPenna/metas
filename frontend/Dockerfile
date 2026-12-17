FROM node:22-alpine

WORKDIR /frontend

COPY . .

RUN npm ci

RUN npm run build

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]