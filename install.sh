#!/bin/bash

# Research Paper Explainer Installation Script
# Complete setup for backend and frontend

set -e  # Exit on any error

echo "🚀 Setting up Research Paper Explainer..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
print_status "Checking prerequisites..."

# Check Python version
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed. Please install Python 3.11 or higher."
    exit 1
fi

PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
print_success "Python $PYTHON_VERSION found"

# Check Node.js version
if ! command -v node &> /dev/null; then
    print_error "Node.js is not installed. Please install Node.js 18 or higher."
    exit 1
fi

NODE_VERSION=$(node --version)
print_success "Node.js $NODE_VERSION found"

# Create virtual environment
print_status "Creating Python virtual environment..."
python3 -m venv venv
source venv/bin/activate
print_success "Virtual environment created and activated"

# Install Python dependencies
print_status "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt
print_success "Python dependencies installed"

# Setup environment
print_status "Setting up environment configuration..."
if [ ! -f .env ]; then
    cp .env.example .env
    print_success "Environment file created from template"
else
    print_warning "Environment file already exists, skipping..."
fi

# Create data directories
print_status "Creating data directories..."
mkdir -p data/{uploads,temp,processed,vector_store,images,logs}
print_success "Data directories created"

# Install frontend dependencies
print_status "Installing frontend dependencies..."
cd frontend
npm install
cd ..
print_success "Frontend dependencies installed"

# Download AI models (optional)
print_status "Downloading AI models..."
print_warning "This may take several minutes and use significant bandwidth..."

# Create models directory
mkdir -p models

# Download sentence transformer model
python3 -c "
from sentence_transformers import SentenceTransformer
print('Downloading sentence transformer model...')
model = SentenceTransformer('all-mpnet-base-v2')
print('Model downloaded successfully!')
"

print_success "AI models setup complete"

# Create startup scripts
print_status "Creating startup scripts..."

# Backend startup script
cat > start_backend.sh << 'EOF'
#!/bin/bash
echo "🚀 Starting Research Paper Explainer Backend..."
source venv/bin/activate
cd backend
python main.py
EOF

# Frontend startup script
cat > start_frontend.sh << 'EOF'
#!/bin/bash
echo "🚀 Starting Research Paper Explainer Frontend..."
cd frontend
npm run dev
EOF

# Complete startup script
cat > start_all.sh << 'EOF'
#!/bin/bash
echo "🚀 Starting Research Paper Explainer (Backend + Frontend)..."

# Function to kill background processes on exit
cleanup() {
    echo "Shutting down..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    exit
}

trap cleanup EXIT

# Start backend
echo "Starting backend server..."
source venv/bin/activate
cd backend
python main.py &
BACKEND_PID=$!

# Wait a moment for backend to start
sleep 3

# Start frontend
echo "Starting frontend server..."
cd ../frontend
npm run dev &
FRONTEND_PID=$!

echo "✅ Both servers started!"
echo "📱 Frontend: http://localhost:3000"
echo "🔧 Backend: http://localhost:8000"
echo "📚 API Docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop both servers"

# Wait for processes
wait $BACKEND_PID $FRONTEND_PID
EOF

# Make scripts executable
chmod +x start_backend.sh start_frontend.sh start_all.sh

print_success "Startup scripts created"

# Final instructions
echo ""
echo "🎉 Installation Complete!"
echo ""
echo "To start the application:"
echo "  ./start_all.sh          # Start both backend and frontend"
echo "  ./start_backend.sh      # Start only backend"
echo "  ./start_frontend.sh     # Start only frontend"
echo ""
echo "Manual start:"
echo "  Backend:  source venv/bin/activate && cd backend && python main.py"
echo "  Frontend: cd frontend && npm run dev"
echo ""
echo "📱 Application URLs:"
echo "  Frontend:    http://localhost:3000"
echo "  Backend:     http://localhost:8000"
echo "  API Docs:    http://localhost:8000/docs"
echo ""
echo "📁 Project Structure:"
echo "  backend/     - FastAPI backend with AI agents"
echo "  frontend/    - React TypeScript frontend"
echo "  data/        - Uploaded papers and processing data"
echo "  logs/        - Application logs"
echo ""
echo "🔧 Configuration:"
echo "  Edit .env file for custom settings"
echo ""
echo "Happy researching! 📚✨"