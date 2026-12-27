# Twiggy Genie Architecture

## Overview
Twiggy Genie combines React, FastAPI, Google Gemini, MCP and SQLAlchemy.

## System Architecture

User -> React Frontend (Vercel) -> FastAPI Backend (Render)
FastAPI -> Gemini Agent -> MCP Server (Render) -> Neon PostgreSQL
FastAPI also accesses the database through SQLAlchemy.

## Components
- Frontend: React and Vite; onboarding, chat, menus, carts and orders.
- Backend: FastAPI; authentication, API endpoints and agent coordination.
- AI Agent: Gemini; interprets requests and selects MCP tools.
- MCP Server: exposes authenticated commerce operations.
- Database: SQLite locally and Neon PostgreSQL in production.

## Main Data Entities
- User: profile, city, diet, allergens and budget.
- Restaurant: restaurant details and availability.
- Dish: menu, price, dietary and allergen metadata.
- CartItem: selected dishes and quantities.
- Order: placed order, total, status and city.
- OrderItem: ordered dish details.
- OrderConfirmation: approval, expiry, usage and cart snapshot.

## Security and Guardrails
- Bearer-token authentication and user-scoped operations.
- Registered-city restaurant searches.
- Backend-enforced dietary and allergen restrictions.
- Unverified allergen information is treated as unknown.
- Explicit order confirmation is required.
- Confirmation ownership, expiry, usage and cart consistency are checked.

## Order Lifecycle
Preview -> Display bill -> Explicit confirmation -> Approval -> Validation -> Placement -> Save order -> Clear cart

## Deployment
- Frontend: Vercel.
- FastAPI: Render.
- MCP: Render.
- Production database: Neon PostgreSQL.
- AI: Google Gemini.

## Design Trade-offs
- MCP separates AI reasoning from commerce execution.
- Backend checks enforce critical business rules independently of AI instructions.
- Conservative allergen handling avoids unsupported safety claims.
- Cart snapshots detect changes between preview and placement.
- SQLite simplifies local development; PostgreSQL supports production.
