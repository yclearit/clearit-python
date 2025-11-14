import onnxruntime as ort
import streamlit as st
from config import Config


class ModelLoader:
    """Handles ONNX model loading and caching."""
    
    @staticmethod
    @st.cache_resource
    def load_model(model_path=None):
        """
        Load ONNX model and return session, input name, and output names.
        
        Args:
            model_path (str): Path to ONNX model file
            
        Returns:
            tuple: (session, input_name, output_names)
        """
        if model_path is None:
            model_path = Config.ONNX_MODEL_PATH
            
        session = ort.InferenceSession(
            model_path, 
            providers=Config.EXECUTION_PROVIDERS
        )
        
        input_name = session.get_inputs()[0].name
        output_names = [out.name for out in session.get_outputs()]
        
        return session, input_name, output_names
