<<<<<<< HEAD

from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect, Depends
from typing import List
from services.ai_service import clean_diagram  # Absolute import
from fastapi.staticfiles import StaticFiles
from routes.ai_routes import router as ai_router
from routes.auth_routes import router as auth_router  # Add this import
from database import engine, Base, get_db
from services.auth_service import get_current_user, get_current_user_manual
from models.models import User, Diagram
from sqlalchemy.orm import Session
from pydantic import BaseModel
import logging
import traceback


# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI()

logger = logging.getLogger(__name__)

app.include_router(ai_router)
app.include_router(auth_router)  # Add this line to include auth endpoints
app.mount("/static", StaticFiles(directory="static", html=True), name="static")

=======
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import List

app = FastAPI()

# Keep track of all connected clients
>>>>>>> 52346da9ae10040b112478c007192f175d88cd21
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

<<<<<<< HEAD
# Schema for diagram data
class DiagramCreate(BaseModel):
    name: str
    diagram_data: str

=======
>>>>>>> 52346da9ae10040b112478c007192f175d88cd21
@app.get("/")
async def get_root():
    return {"message": "WebSocket Server is Running 🚀"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
<<<<<<< HEAD
    # Manual token extraction from headers
    token = websocket.headers.get("authorization")
    if not token or not token.startswith("Bearer "):
        await websocket.close(code=1008, reason="Authentication required")
        return

    token = token[7:]  # Remove "Bearer " prefix
    db = next(get_db())  # Get DB session
    try:
        current_user = get_current_user_manual(token, db)  # Call manual version
        if not current_user:
            await websocket.close(code=1008, reason="Invalid token")
            return
    except Exception as e:
        logger.error(f"Auth error: {e}")
        await websocket.close(code=1008, reason="Authentication failed")
        db.close()
        return

=======
>>>>>>> 52346da9ae10040b112478c007192f175d88cd21
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
<<<<<<< HEAD
            await manager.broadcast(data)
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        if websocket in manager.active_connections:
            manager.disconnect(websocket)
        await websocket.close(code=1011, reason=str(e))
    finally:
        db.close()
        
@app.post("/analyze-diagram")
async def analyze_diagram(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        # 1️⃣ Make sure the file is a PNG
        if file.content_type != "image/png":
            return {"error": "File must be a PNG"}

        # 2️⃣ Read the file bytes
        image_bytes = await file.read()

        # 3️⃣ Call the AI cleaning function
        result = await clean_diagram(image_bytes)

        # 4️⃣ Save the cleaned result to your database
        diagram = Diagram(
            user_id=current_user.id,
            name=file.filename.replace(".png", "_cleaned"),
            diagram_data=result.get("cleaned_data", "{}")
        )
        db.add(diagram)
        db.commit()
        db.refresh(diagram)

        # 5️⃣ Return success message
        return {
            "message": "Diagram analyzed and saved successfully!",
            "diagram_id": diagram.id,
            "data": result
        }

    except Exception as e:
        # 🧯 If anything fails (e.g., AI or DB error)
        print("Error analyzing diagram:", e)
        return {"error": "Something went wrong while analyzing the diagram. Please try again."}

# Example protected endpoint to save a diagram manually
@app.post("/save-diagram")
async def save_diagram(
    diagram: DiagramCreate,  # JSON body (name, diagram_data)
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)  # Auth token for user_id
):
    db_diagram = Diagram(
        user_id=current_user.id,
        name=diagram.name,
        diagram_data=diagram.diagram_data
    )
    db.add(db_diagram)
    db.commit()
    db.refresh(db_diagram)
    return {"message": "Diagram saved", "diagram_id": db_diagram.id}

# ---------------- WEEK 4 FEATURE ----------------
@app.get("/share-diagram/{diagram_id}")
async def share_diagram(diagram_id: int, db: Session = Depends(get_db)):
    """
    Week 4 Feature: Allows users to get a public link and view a saved diagram by ID.
    """
    diagram = db.query(Diagram).filter(Diagram.id == diagram_id).first()
    if not diagram:
        return {"error": "Diagram not found"}

    return {
        "message": "Diagram shared successfully!",
        "share_url": f"http://127.0.0.1:8000/diagram/{diagram_id}",
        "name": diagram.name,
        "data": diagram.diagram_data
    }
# ---------------- NEW WEEK 4 CODE ----------------
@app.get("/share-diagram/{diagram_id}")
async def share_diagram(diagram_id: int, db: Session = Depends(get_db)):
    """
    Week 4 Feature: Get a public link and data for any saved diagram.
    """
    diagram = db.query(Diagram).filter(Diagram.id == diagram_id).first()
    if not diagram:
        return {"error": "Diagram not found"}

    return {
        "message": "Diagram shared successfully",
        "share_url": f"http://127.0.0.1:8000/diagram/{diagram_id}",
        "name": diagram.name,
        "data": diagram.diagram_data
    }
=======
            # Broadcast received message to all clients
            await manager.broadcast(data)
    except WebSocketDisconnect:
        manager.disconnect(websocket)
>>>>>>> 52346da9ae10040b112478c007192f175d88cd21
