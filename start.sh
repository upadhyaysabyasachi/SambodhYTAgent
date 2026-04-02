#!/usr/bin/env bash
# Sambodh IAS Content Agent — Start Script
# Finds available ports, configures env, starts backend + dashboard

set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
DASHBOARD_DIR="$ROOT_DIR/dashboard"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Find an available port starting from a base
find_port() {
  local port=$1
  while lsof -i :"$port" >/dev/null 2>&1; do
    port=$((port + 1))
  done
  echo "$port"
}

# Cleanup on exit
cleanup() {
  echo ""
  echo -e "${YELLOW}Shutting down...${NC}"
  [[ -n "$BACKEND_PID" ]] && kill "$BACKEND_PID" 2>/dev/null && echo "  Backend stopped"
  [[ -n "$DASHBOARD_PID" ]] && kill "$DASHBOARD_PID" 2>/dev/null && echo "  Dashboard stopped"
  exit 0
}
trap cleanup SIGINT SIGTERM

# --- Find available ports ---
BACKEND_PORT=$(find_port 8080)
DASHBOARD_PORT=$(find_port 3000)

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}  Sambodh IAS Content Agent${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "  Backend port:   ${GREEN}$BACKEND_PORT${NC}"
echo -e "  Dashboard port: ${GREEN}$DASHBOARD_PORT${NC}"
echo ""

# --- Check backend .env ---
if [ ! -f "$BACKEND_DIR/.env" ]; then
  echo -e "${YELLOW}Warning: backend/.env not found. Copy from .env.example and add your keys:${NC}"
  echo "  cp backend/.env.example backend/.env"
  exit 1
fi

# --- Update dashboard .env.local with correct backend port ---
cat > "$DASHBOARD_DIR/.env.local" <<EOF
NEXT_PUBLIC_SUPABASE_URL=$(grep SUPABASE_URL "$BACKEND_DIR/.env" | head -1 | cut -d= -f2-)
NEXT_PUBLIC_SUPABASE_ANON_KEY=$(grep SUPABASE_ANON_KEY "$BACKEND_DIR/.env" | cut -d= -f2- 2>/dev/null || echo "")
NEXT_PUBLIC_API_URL=http://localhost:$BACKEND_PORT
EOF
echo -e "  Dashboard .env.local updated (API → localhost:$BACKEND_PORT)"

# --- Update backend CORS to allow dashboard port ---
export DASHBOARD_ORIGIN="http://localhost:$DASHBOARD_PORT"

# --- Start Backend ---
echo ""
echo -e "${GREEN}Starting backend...${NC}"
cd "$BACKEND_DIR"
.venv/bin/uvicorn src.main:app \
  --host 0.0.0.0 \
  --port "$BACKEND_PORT" \
  --reload \
  > /tmp/sambodh-backend.log 2>&1 &
BACKEND_PID=$!

# Wait for backend to be ready
for i in $(seq 1 15); do
  if curl -s "http://localhost:$BACKEND_PORT/" >/dev/null 2>&1; then
    echo -e "  Backend ready (PID $BACKEND_PID)"
    break
  fi
  sleep 1
done

if ! curl -s "http://localhost:$BACKEND_PORT/" >/dev/null 2>&1; then
  echo -e "${YELLOW}Backend failed to start. Check /tmp/sambodh-backend.log${NC}"
  cat /tmp/sambodh-backend.log | tail -10
  exit 1
fi

# --- Start Dashboard ---
echo -e "${GREEN}Starting dashboard...${NC}"
cd "$DASHBOARD_DIR"
PORT=$DASHBOARD_PORT npm run dev > /tmp/sambodh-dashboard.log 2>&1 &
DASHBOARD_PID=$!

# Wait for dashboard to be ready
for i in $(seq 1 30); do
  if curl -s "http://localhost:$DASHBOARD_PORT/" >/dev/null 2>&1; then
    echo -e "  Dashboard ready (PID $DASHBOARD_PID)"
    break
  fi
  sleep 1
done

# --- Print access info ---
echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "  ${GREEN}Dashboard:${NC}  http://localhost:$DASHBOARD_PORT"
echo -e "  ${GREEN}API Docs:${NC}   http://localhost:$BACKEND_PORT/docs"
echo -e "  ${GREEN}API Root:${NC}   http://localhost:$BACKEND_PORT/"
echo -e ""
echo -e "  ${GREEN}Test pipeline:${NC}"
echo -e "    cd backend && .venv/bin/python test_pipeline.py 3"
echo -e ""
echo -e "  ${GREEN}Trigger full pipeline:${NC}"
echo -e "    curl -X POST http://localhost:$BACKEND_PORT/api/pipeline/trigger/sync \\"
echo -e "      -H 'Content-Type: application/json' -d '{\"max_articles\": 5}'"
echo -e ""
echo -e "  Logs: /tmp/sambodh-backend.log, /tmp/sambodh-dashboard.log"
echo -e "  ${YELLOW}Press Ctrl+C to stop both servers${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

# Keep script alive, tailing both logs
wait
