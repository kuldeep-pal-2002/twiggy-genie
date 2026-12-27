# 🍽️ Twiggy Genie

**An AI-powered food ordering assistant built with React, FastAPI, Gemini, and the Model Context Protocol (MCP).**

Twiggy Genie helps users discover restaurants, explore menus, manage carts, and place orders through a conversational AI interface while respecting dietary preferences and allergen restrictions.

## ✨ Features

- **Conversational AI:** Natural-language food discovery and ordering powered by Google Gemini.
- **Restaurant discovery:** Search restaurants using the authenticated user's registered city.
- **Menu exploration:** Browse dishes and their prices, dietary information, spice levels, and allergens.
- **Dietary preferences:** Support for vegetarian, Jain, eggetarian, and non-vegetarian preferences.
- **Allergen awareness:** Treats unverified allergen information as unknown and blocks unsafe cart additions.
- **Cart management:** Add items, view carts, and preview orders.
- **Order confirmation:** Requires explicit user confirmation before placing an order.
- **Order management:** View, track, and cancel orders.
- **MCP integration:** Connects the Gemini agent to commerce tools through an MCP server.

## 🏗️ Architecture

```text
                 React Frontend
                       |
                       v
                FastAPI Backend
                       |
                       v
                 Gemini AI Agent
                       |
                       v
                  MCP Server
                       |
                       v
              Neon PostgreSQL (production) / SQLite (local)
                       |
              Restaurants & Dishes
                  Seed Dataset
```

## 📸 Application Screenshots

### Restaurant Discovery

Explore restaurants, browse cuisines, and discover food options based on your preferences.

![Twiggy Genie Restaurant Discovery](screenshots/twiggy-genie-discover.jpg)

### User Onboarding

Set your food preference, allergen restrictions, city, and order budget to personalize your experience.

![Twiggy Genie Onboarding](screenshots/twiggy-genie-onboarding.jpg)
## 🌐 Live Application
- Frontend: https://twiggy-genie-silk-nu.vercel.app/
- GitHub: https://github.com/kuldeep-pal-2002/twiggy-genie
- Backend health: https://twiggy-genie-0yn2.onrender.com/health

## 🛠️ Local Setup
### Requirements
- Python 3
- Node.js and npm
- Google Gemini API key

### 1. Configure the backend
From the project root:

    cd backend
    python -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env

Add your Gemini API key to backend/.env. Do not commit this file.
Without DATABASE_URL, local development uses SQLite.

### 2. Start the MCP server
Open a terminal in the backend directory, activate the virtual environment, and run:

    python -m app.mcp_server

### 3. Start the FastAPI backend
In another terminal, activate the same virtual environment in backend and run:

    uvicorn app.main:app --reload --port 8000

### 4. Start the frontend
From the project root, open another terminal and run:

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173 in your browser.

## 🧪 Testing and Verification
- Python modules checked using py_compile.
- Frontend production build completed successfully.
- Restaurant discovery, menu browsing, cart operations and order preview tested.
- Local checkout and order placement tested successfully.
- Live frontend and backend deployment checked.

## 🔐 Test Access
Create a user profile through the onboarding flow. There are no shared public test credentials.

## 🤖 AI Usage
- Google Gemini powers the conversational food-ordering agent.
- The agent discovers and invokes MCP tools to perform commerce operations.
- AI assistance was used during development for implementation guidance, debugging and documentation.
- Critical business rules are independently enforced by backend code.

## 📌 Feature Status
- Implemented: onboarding, restaurant discovery, menu browsing, dietary preferences, allergen-aware filtering, cart management and order preview.
- Implemented: explicit order confirmation, order placement, order history, tracking and cancellation.
- Verified: local checkout flow and deployed application availability.

## 📚 Technical Documentation
- See [ARCHITECTURE.md](ARCHITECTURE.md) for system architecture, data entities, security guardrails, order lifecycle and design trade-offs.
- See [backend/.env.example](backend/.env.example) for environment variable configuration.
