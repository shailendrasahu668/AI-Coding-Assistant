# AI Coding Assistant

An offline Python coding assistant that helps you generate, test, and refine Python functions using local LLMs or OpenAI's API. Built with a FastAPI backend and React frontend.

## Features

- **Function Node Creation**: Define Python functions with input/output schemas and constraints
- **Automatic Code Generation**: Uses LLMs to generate Python code based on your specifications
- **Test Generation and Execution**: Automatically generates and runs tests for your functions
- **Visual Node-Based Interface**: Interactive canvas for managing function and tester nodes
- **Offline Support**: Works with local LLMs (Ollama) for complete privacy
- **OpenAI Integration**: Optional cloud-based LLM support

## Tech Stack

### Backend
- **FastAPI**: High-performance web framework
- **Pydantic**: Data validation and settings management
- **OpenAI API**: For cloud LLM integration
- **Ollama**: For local LLM support

### Frontend
- **React**: UI library with TypeScript
- **Vite**: Fast build tool and dev server
- **Node.js**: JavaScript runtime

## Prerequisites

- Python 3.11+
- Node.js 16+
- Ollama (for local LLM support) - [Install here](https://ollama.ai/)

## Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd coding-assistant
   ```

2. **Set up the backend**
   ```bash
   cd backend
   python -m venv coding_assit_env
   # On Windows
   coding_assit_env\Scripts\activate
   # On macOS/Linux
   source coding_assit_env/bin/activate
   pip install -r requirements.txt
   ```

3. **Set up the frontend**
   ```bash
   cd ../frontend
   npm install
   ```

## Configuration

1. **Copy the environment file**
   ```bash
   cp .env.example .env
   ```

2. **Configure your settings in `.env`**
   - Set `LLM_PROVIDER` to `"local"` for Ollama or `"openai"` for OpenAI
   - If using OpenAI, add your `OPENAI_API_KEY`
   - Adjust other settings as needed

3. **Start Ollama (if using local LLM)**
   ```bash
   ollama serve
   # In another terminal
   ollama pull qwen2.5-coder:7b-instruct
   ```

## Running the Application

1. **Start the backend**
   ```bash
   cd backend
   # Activate virtual environment if not already
   coding_assit_env\Scripts\activate  # Windows
   uvicorn app.main:app --reload
   ```

2. **Start the frontend** (in a new terminal)
   ```bash
   cd frontend
   npm run dev
   ```

3. **Open your browser**
   - Frontend: http://localhost:5173
   - Backend API docs: http://localhost:8000/docs

## Usage

1. **Create Function Nodes**: Use the side panel to define Python functions with descriptions, input/output schemas, and constraints.

2. **Generate Code**: The system will automatically generate Python code based on your specifications using the configured LLM.

3. **Run Tests**: Tester nodes will generate and execute tests to validate your functions.

4. **Visual Interface**: Use the node canvas to connect and manage your function and tester nodes.

## API Endpoints

- `GET /health` - Health check
- `GET /nodes` - List all nodes
- `POST /nodes/function` - Create a function node
- `POST /nodes/tester` - Create a tester node
- `PUT /nodes/{node_id}` - Update a node
- `DELETE /nodes/{node_id}` - Delete a node

## Development

### Backend
- Run tests: `python -m pytest`
- Format code: `black .`
- Lint: `flake8`

### Frontend
- Build: `npm run build`
- Lint: `npm run lint`
- Preview: `npm run preview`

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.