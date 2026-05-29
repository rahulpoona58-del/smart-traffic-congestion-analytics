FROM node:18-alpine

WORKDIR /app

# Copy package lock definitions
COPY package.json .

# Install dependencies
RUN npm install

# Copy frontend source files
COPY . .

# Expose default Vite development port
EXPOSE 5173

# Start development server
CMD ["npm", "run", "dev"]
