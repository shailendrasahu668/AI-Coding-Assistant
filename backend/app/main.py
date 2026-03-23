from __future__ import annotations

import uuid

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .models import FunctionConstraints, FunctionNode, TesterNode
from .schemas import CreateFunctionNodeRequest, CreateTesterNodeRequest, UpdateNodeRequest
from .services.codegen_service import generate_code_for_function_node
from .services.spec_service import normalize_function_spec
from .services.test_runner import run_tests
from .services.testgen_service import generate_tests_for_node
from .store import store

app = FastAPI(title="Offline Python Assistant V1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/nodes")
def list_nodes() -> dict:
    return {
        "function_nodes": [n.model_dump() for n in store.function_nodes.values()],
        "tester_nodes": [n.model_dump() for n in store.tester_nodes.values()],
    }


@app.post("/nodes/function")
def create_function_node(req: CreateFunctionNodeRequest) -> dict:
    node = FunctionNode(
        id=f"fn_{uuid.uuid4().hex[:8]}",
        name=req.name,
        function_name=req.function_name,
        user_description=req.user_description,
        input_schema=req.input_schema,
        output_schema=req.output_schema,
        constraints=FunctionConstraints(**req.constraints),
    )
    store.add_function_node(node)
    return node.model_dump()


@app.post("/nodes/tester")
def create_tester_node(req: CreateTesterNodeRequest) -> dict:
    # Validate target function node exists
    if req.target_node_id not in store.function_nodes:
        raise HTTPException(status_code=404, detail="Target function node not found")
    
    # Prevent duplicate testers for the same function node
    existing_tester = next(
        (t for t in store.tester_nodes.values() if t.target_node_id == req.target_node_id),
        None
    )
    if existing_tester:
        raise HTTPException(status_code=400, detail="A tester already exists for this function node")
    
    node = TesterNode(id=f"ts_{uuid.uuid4().hex[:8]}", target_node_id=req.target_node_id, name=req.name)
    store.add_tester_node(node)
    return node.model_dump()


@app.delete("/nodes/{node_id}")
def delete_node(node_id: str) -> dict:
    deleted = store.delete_node(node_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Node not found")
    return {"deleted": True, "node_id": node_id}

@app.patch("/nodes/function/{node_id}")
def update_function_node(node_id: str, req: UpdateNodeRequest) -> dict:
    node = store.function_nodes.get(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Function node not found")

    data = req.model_dump(exclude_none=True)
    for k, v in data.items():
        setattr(node, k, v)
    return node.model_dump()

@app.post("/nodes/function/{node_id}/normalize-spec")
def normalize_spec(node_id: str) -> dict:
    node = store.function_nodes.get(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Function node not found")
    try:
        normalize_function_spec(node)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e)) from e
    return node.model_dump()

@app.post("/nodes/function/{node_id}/generate-code")
def generate_code(node_id: str) -> dict:
    node = store.function_nodes.get(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Function node not found")
    try:
        generate_code_for_function_node(node)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e)) from e
    return node.model_dump()

@app.post("/nodes/tester/{tester_id}/generate-tests")
def generate_tests(tester_id: str) -> dict:
    tester = store.tester_nodes.get(tester_id)
    if not tester:
        raise HTTPException(status_code=404, detail="Tester node not found")
    fn_node = store.function_nodes.get(tester.target_node_id)
    if not fn_node:
        raise HTTPException(status_code=404, detail="Target function node not found")
    try:
        generate_tests_for_node(fn_node, tester)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e)) from e
    return tester.model_dump()

@app.post("/nodes/tester/{tester_id}/run")
def run_tester(tester_id: str) -> dict:
    tester = store.tester_nodes.get(tester_id)
    if not tester:
        raise HTTPException(status_code=404, detail="Tester node not found")
    fn_node = store.function_nodes.get(tester.target_node_id)
    if not fn_node:
        raise HTTPException(status_code=404, detail="Target function node not found")
    try:
        run_tests(fn_node, tester)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e)) from e
    return tester.model_dump()