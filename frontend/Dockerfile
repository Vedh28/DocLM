FROM node:20-alpine

WORKDIR /app

COPY package.json /app/
COPY tsconfig.json /app/
COPY next.config.mjs /app/
COPY postcss.config.js /app/
COPY tailwind.config.ts /app/
COPY next-env.d.ts /app/
COPY app /app/app
COPY components /app/components
COPY lib /app/lib

RUN npm install

EXPOSE 3000

CMD ["npm", "run", "dev", "--", "-H", "0.0.0.0"]

