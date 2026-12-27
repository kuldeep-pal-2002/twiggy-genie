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
              SQLite Database
                       |
              Restaurants & Dishes
                  Seed Dataset

## 📸 Application Screenshots

### Restaurant Discovery

Explore restaurants, browse cuisines, and discover food options based on your preferences.

![Twiggy Genie Restaurant Discovery](screenshots/twiggy-genie-discover.jpg)

### User Onboarding

Set your food preference, allergen restrictions, city, and order budget to personalize your experience.

![Twiggy Genie Onboarding](screenshots/twiggy-genie-onboarding.jpg)