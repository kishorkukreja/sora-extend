#!/bin/bash

# Sora Extend - Quick Start Script

echo "======================================"
echo "Sora Extend - Quick Start"
echo "======================================"
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "Error: .env file not found!"
    echo "Please create .env file from .env.example and configure it."
    echo ""
    echo "Run: cp .env.example .env"
    echo "Then edit .env with your OpenAI API key and secret key."
    exit 1
fi

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "Error: Docker is not installed!"
    echo "Please install Docker first: https://docs.docker.com/get-docker/"
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "Error: Docker Compose is not installed!"
    echo "Please install Docker Compose first: https://docs.docker.com/compose/install/"
    exit 1
fi

echo "Starting Sora Extend..."
echo ""

# Create necessary directories
mkdir -p uploads data

# Build and start containers
docker-compose up --build

echo ""
echo "======================================"
echo "Sora Extend started successfully!"
echo "Access the app at: http://localhost:8000/login"
echo "======================================"
