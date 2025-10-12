from fastapi import (
    FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect, 
    Depends, HTTPException, status
)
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


# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI()

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

logger = logging.getLogger(__name__)

app.include_router(ai_router)
app.include_router(auth_router)  # Add this line to include auth endpoints
app.mount("/static", StaticFiles(directory="static", html=True), name="static")

# Keep track of all connected clients
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.user_connections: dict = {}  # Track connections by user
        logger.info("ConnectionManager initialized")

    async def connect(self, websocket: WebSocket, user_id: int = None):
        if websocket not in self.active_connections:
            self.active_connections.append(websocket)
            if user_id:
                self.user_connections[user_id] = websocket
            logger.info(f"New connection added. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            # Remove from user connections if present
            for user_id, ws in list(self.user_connections.items()):
                if ws == websocket:
                    del self.user_connections[user_id]
            logger.info(f"Connection removed. Total connections: {len(self.active_connections)}")

    async def broadcast(self, message: str):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Error broadcasting to connection: {e}")
                disconnected.append(connection)
        
        # Clean up failed connections
        for conn in disconnected:
            self.disconnect(conn)

manager = ConnectionManager()

# Schema for diagram data
class DiagramCreate(BaseModel):
    name: str
    diagram_data: str

@app.get("/")
async def get_root():
    return {"message": "WebSocket Server is Running 🚀"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    logger.info("New WebSocket connection attempt")
    db = None
    
    try:
        # Accept the connection first
        await websocket.accept()
        logger.info("WebSocket connection accepted")

        # Wait for authentication message
        auth_data = await websocket.receive_text()
        auth_data = auth_data.strip()
        token = auth_data[7:] if auth_data.startswith('Bearer ') else auth_data

        logger.info("Attempting authentication")
        db = next(get_db())
        current_user = get_current_user_manual(token, db)
        
        if not current_user:
            logger.error("Invalid token or user not found")
            await websocket.close(code=1008, reason="Invalid token")
            return
            
        logger.info(f"User authenticated: {current_user.username}")
        await manager.connect(websocket, current_user.id)
        
        # Main message loop
        while True:
            data = await websocket.receive_text()
            await manager.broadcast(data)
            
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}")
        if websocket in manager.active_connections:
            manager.disconnect(websocket)
        await websocket.close(code=1011, reason=str(e))
    finally:
        if db:
            db.close()
        logger.info("WebSocket connection closed")

    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            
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
    try:
        # Validate input
        if not diagram.name or not diagram.diagram_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Name and diagram data are required"
            )

        logger.info(f"Saving diagram for user {current_user.username}")

        # Create diagram entry
        db_diagram = Diagram(
            user_id=current_user.id,
            name=diagram.name,
            diagram_data=diagram.diagram_data
        )

        try:
            db.add(db_diagram)
            db.commit()
            db.refresh(db_diagram)
            logger.info(f"Diagram saved successfully with id {db_diagram.id}")
            return {
                "message": "Diagram saved",
                "diagram_id": db_diagram.id,
                "name": db_diagram.name
            }

        except Exception as db_error:
            db.rollback()
            logger.error(f"Database error: {str(db_error)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to save diagram to database"
            )

    except HTTPException:
        raise  # Re-raise HTTP exceptions
    except Exception as e:
        logger.error(f"Unexpected error in save_diagram: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred"
        )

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
