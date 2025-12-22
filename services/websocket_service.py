"""
WebSocket Service for Real-time Interactive Features
Handles bidirectional communication for live updates
"""
import asyncio
import json
import logging
from typing import Dict, Set, Optional, Callable
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages WebSocket connections for real-time updates"""
    
    def __init__(self):
        """Initialize WebSocket manager"""
        self.active_connections: Set[WebSocket] = set()
        self.connection_metadata: Dict[WebSocket, Dict] = {}
    
    async def connect(self, websocket: WebSocket, client_id: Optional[str] = None):
        """Accept a new WebSocket connection"""
        await websocket.accept()
        self.active_connections.add(websocket)
        self.connection_metadata[websocket] = {
            "client_id": client_id or f"client_{len(self.active_connections)}",
            "connected_at": datetime.now().isoformat()
        }
        logger.info(f"WebSocket connected: {self.connection_metadata[websocket]['client_id']}")
    
    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection"""
        if websocket in self.active_connections:
            client_id = self.connection_metadata.get(websocket, {}).get('client_id', 'unknown')
            self.active_connections.remove(websocket)
            if websocket in self.connection_metadata:
                del self.connection_metadata[websocket]
            logger.info(f"WebSocket disconnected: {client_id}")
    
    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """Send a message to a specific WebSocket connection"""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending message: {str(e)}")
            self.disconnect(websocket)
    
    async def broadcast(self, message: dict):
        """Broadcast a message to all connected clients"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Error broadcasting to {self.connection_metadata.get(connection, {}).get('client_id')}: {str(e)}")
                disconnected.append(connection)
        
        # Clean up disconnected connections
        for conn in disconnected:
            self.disconnect(conn)
    
    async def send_progress_update(
        self,
        websocket: WebSocket,
        progress: float,
        message: str,
        data: Optional[Dict] = None
    ):
        """Send a progress update to a client"""
        update = {
            "type": "progress",
            "progress": progress,
            "message": message,
            "timestamp": datetime.now().isoformat()
        }
        if data:
            update["data"] = data
        
        await self.send_personal_message(update, websocket)
    
    async def send_analysis_result(
        self,
        websocket: WebSocket,
        analysis_id: str,
        colors: list,
        pixel_map: dict
    ):
        """Send color analysis results to a client"""
        message = {
            "type": "analysis_complete",
            "analysis_id": analysis_id,
            "colors": colors,
            "pixel_map": pixel_map,
            "timestamp": datetime.now().isoformat()
        }
        await self.send_personal_message(message, websocket)
    
    async def send_highlight_request(
        self,
        websocket: WebSocket,
        color_name: str,
        pixel_coordinates: list
    ):
        """Send pixel highlight data to a client"""
        message = {
            "type": "highlight",
            "color": color_name,
            "pixels": pixel_coordinates,
            "timestamp": datetime.now().isoformat()
        }
        await self.send_personal_message(message, websocket)


# Global WebSocket manager instance
websocket_manager = WebSocketManager()


# WebSocket endpoint handler (to be added to FastAPI app)
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint handler"""
    await websocket_manager.connect(websocket)
    
    try:
        while True:
            # Receive messages from client
            data = await websocket.receive_json()
            
            message_type = data.get("type")
            
            if message_type == "ping":
                # Respond to ping
                await websocket_manager.send_personal_message({
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                }, websocket)
            
            elif message_type == "color_selected":
                # Client selected a color, request highlighting
                color_name = data.get("color")
                analysis_id = data.get("analysis_id")
                
                # In a real implementation, you'd look up pixels from storage
                # For now, just acknowledge
                await websocket_manager.send_personal_message({
                    "type": "color_selected_ack",
                    "color": color_name,
                    "message": "Highlighting pixels..."
                }, websocket)
            
            elif message_type == "mask_edit":
                # Client is editing mask in real-time
                # Could stream edits to other clients for collaboration
                pass
            
    except WebSocketDisconnect:
        websocket_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}")
        websocket_manager.disconnect(websocket)

