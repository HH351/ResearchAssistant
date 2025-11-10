#!/bin/bash

# Fast Start Script for Research Assistant Project
# This script sets up and starts both backend and frontend development servers
# Note: Uses Conda environment 'easy_research'

set -e  # Exit on error

echo "🚀 Starting Research Assistant Project..."
echo "============================================"
echo "🐍 Using Conda environment: easy_research"
echo ""

# Color codes for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Function to print colored output
print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

# Function to check and initialize conda
initialize_conda() {
    print_success "Checking conda availability..."

    # Try with type (checks for functions) and fall back to command -v
    if ! type conda &>/dev/null && ! command -v conda &>/dev/null; then
        print_warning "Conda not found in current shell. Attempting to initialize..."

        # Common conda installation paths
        local CONDA_INIT_PATHS=(
            "$HOME/anaconda3/etc/profile.d/conda.sh"
            "$HOME/miniconda3/etc/profile.d/conda.sh"
            "$HOME/.conda/etc/profile.d/conda.sh"
            "/opt/conda/etc/profile.d/conda.sh"
        )

        # Try to source the initialization script
        local CONDA_SOURCED=false
        for INIT_PATH in "${CONDA_INIT_PATHS[@]}"; do
            if [ -f "$INIT_PATH" ]; then
                print_success "Found conda initialization at $INIT_PATH"
                source "$INIT_PATH"
                CONDA_SOURCED=true
                break
            fi
        done

        if [ "$CONDA_SOURCED" = false ]; then
            print_error "Conda initialization script not found in common locations"
            print_error "Please ensure conda is installed and properly initialized"
            print_error ""
            print_error "If conda is installed, you may need to run:"
            print_error "    source ~/[mini]anaconda3/etc/profile.d/conda.sh"
            exit 1
        fi
    fi

    # Verify conda actually works
    if ! conda --version &>/dev/null; then
        print_error "Conda command exists but is not functional"
        exit 1
    fi

    print_success "Conda initialized: $(conda --version 2>&1)"
}

# Check if required commands exist
check_command() {
    if ! command -v $1 &> /dev/null; then
        print_error "$1 is not installed or not in PATH"
        exit 1
    fi
}

print_success "Checking prerequisites..."

# Use enhanced conda check (replaces simple check_command conda)
initialize_conda  # <--- FIXED: Now properly checks for conda shell function

check_command pnpm
check_command mysql
check_command curl
check_command python3

# Check if MySQL is running
echo ""
echo "🔍 Checking MySQL service..."
if ! mysqladmin ping -h localhost --silent 2>/dev/null; then
    print_warning "MySQL is not running. Starting MySQL..."
    sudo service mysql start
    sleep 3
fi
print_success "MySQL is running"

# Check if Conda environment exists and is activated
CONDA_ENV="easy_research"
if conda info --envs | grep -q "${CONDA_ENV}"; then
    print_success "Conda environment '${CONDA_ENV}' exists"

    # Check if environment is already activated
    if [ "$CONDA_DEFAULT_ENV" != "${CONDA_ENV}" ]; then
        print_warning "Conda environment '${CONDA_ENV}' is not activated"
        print_warning "Please activate it: conda activate ${CONDA_ENV}"
        print_warning "Then run this script again"
        exit 1
    fi
    print_success "Conda environment '${CONDA_ENV}' is activated"
else
    print_error "Conda environment '${CONDA_ENV}' not found"
    print_error "Please create it: conda create -n ${CONDA_ENV} python=3.10"
    print_error "Then run this script again"
    exit 1
fi

# Backend setup
echo ""
echo "🏗️  Setting up Backend..."
echo "-------------------------"

# Check if backend directory exists
if [ ! -d "backend" ]; then
    print_error "Backend directory not found. Please run this script from project root."
    exit 1
fi

cd backend

# Check and setup .env file
if [ ! -f ".env" ]; then
    print_warning ".env file not found in backend/"
    if [ -f ".env.example" ]; then
        print_success "Creating .env from .env.example..."
        cp .env.example .env
        print_warning "Please review backend/.env and update with your configuration"
        print_warning "Then run this script again"
        exit 0
    else
        print_error ".env.example not found. Cannot create .env file."
        exit 1
    fi
else
    print_success ".env file exists"
fi

print_success "Using Conda environment: $CONDA_DEFAULT_ENV"

# Install/update dependencies
print_success "Installing backend dependencies..."
pip install -r requirements.txt

# Extract database credentials from .env
print_success "Extracting database credentials..."
DB_URL=$(grep "^DATABASE_URL" .env | cut -d'=' -f2-)
DB_USER=$(echo $DB_URL | grep -oP '://\K[^:]+' | cut -d':' -f1)
DB_PASS=$(echo $DB_URL | grep -oP '://[^:]+:\K[^@]+')
DB_NAME=$(echo $DB_URL | grep -oP '@[^/]+/\K[^?]+' | cut -d'?' -f1)

if [ -z "$DB_USER" ] || [ -z "$DB_PASS" ] || [ -z "$DB_NAME" ]; then
    print_warning "Could not parse database credentials from .env"
    print_warning "Using default credentials"
    DB_USER="root"
    DB_PASS=""
    DB_NAME="research_assistant"
else
    print_success "Using database: $DB_NAME@localhost"
fi

# Check if database exists and create if needed
print_success "Checking database..."
mysql -u "$DB_USER" -p"$DB_PASS" -h localhost -e "CREATE DATABASE IF NOT EXISTS ${DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;" 2>/dev/null || print_warning "Database may already exist or credentials may be incorrect"

# Run database migrations or initialization
if [ -f "research_assistant.sql" ]; then
    # Check if tables already exist
    TABLE_COUNT=$(mysql -u "$DB_USER" -p"$DB_PASS" -h localhost -e \
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='$DB_NAME' AND table_name='users';" \
        -s -N 2>/dev/null || echo "0")

    if [ "$TABLE_COUNT" -eq "0" ]; then
        print_success "Initializing database schema for first time..."
        mysql -u "$DB_USER" -p"$DB_PASS" -h localhost "$DB_NAME" < research_assistant.sql 2>/dev/null || print_warning "Database may already be initialized or credentials may be incorrect"
    else
        print_success "Database schema already exists, skipping initialization"
    fi
fi

cd ..

# Frontend setup
echo ""
echo "🎨 Setting up Frontend..."
echo "------------------------"

# Check if frontend dependencies are installed
if [ ! -d "node_modules" ]; then
    print_warning "Frontend dependencies not found. Installing..."
    pnpm install
else
    print_success "Frontend dependencies already installed"
fi

echo ""
echo "═══════════════════════════════════════════════════"
echo "✅ Setup complete! Starting development servers..."
echo "═══════════════════════════════════════════════════"
echo ""

# Start backend in background
API_PORT=$(grep "^API_PORT" backend/.env | cut -d'=' -f2)
if [ -z "$API_PORT" ]; then
    API_PORT=8006
fi
echo "🔄 Starting backend server on http://localhost:$API_PORT..."
cd backend
python main.py >> backend.log 2>&1 &
BACKEND_PID=$!
cd ..
print_success "Backend started with PID: $BACKEND_PID"

# Wait for backend to be ready
echo "⏳ Waiting for backend to initialize..."
WAIT_COUNT=0
while ! curl -s http://localhost:$API_PORT/health >/dev/null; do
    sleep 1
    WAIT_COUNT=$((WAIT_COUNT + 1))
    if [ $WAIT_COUNT -gt 30 ]; then
        print_error "Backend failed to start within 30 seconds"
        kill $BACKEND_PID 2>/dev/null || true
        exit 1
    fi
done
print_success "Backend is ready!"

# Start frontend
echo ""
echo "🔄 Starting frontend development server on http://localhost:5173..."
pnpm dev &
FRONTEND_PID=$!
print_success "Frontend started with PID: $FRONTEND_PID"

# Wait a moment for frontend to start
sleep 3

# Create stop script
echo ""
echo "📄 Creating stop script..."
cat > stop.sh << 'EOF'
#!/bin/bash
echo "🛑 Stopping Research Assistant..."
# Kill backend (Python)
pkill -f "python main.py" 2>/dev/null || echo "Backend not running"
# Kill frontend (Vite)
pkill -f "vite" 2>/dev/null || echo "Frontend not running"
echo "✓ Project stopped"
EOF

chmod +x stop.sh

# Create restart script
echo ""
echo "📄 Creating restart script..."
cat > restart.sh << 'EOF'
#!/bin/bash
./stop.sh
sleep 2
./start.sh
EOF

chmod +x restart.sh

echo ""
echo "═══════════════════════════════════════════════════"
echo "🎉 Project is running!"
echo "═══════════════════════════════════════════════════"
echo ""
echo "📊 Status:"
echo "   • Backend: http://localhost:$API_PORT"
echo "   • Frontend: http://localhost:5173"
echo "   • API Docs: http://localhost:$API_PORT/docs"
echo ""
echo "🛠️  Management:"
echo "   • View logs: tail -f backend/*.log"
echo "   • Stop all: ./stop.sh"
echo "   • Restart: ./restart.sh"
echo ""

# Handle cleanup on script exit
trap "echo ''; echo '⏹️  Shutting down...'; ./stop.sh" INT TERM

# Keep script running until Ctrl+C
print_success "Press Ctrl+C to stop the project"
wait
