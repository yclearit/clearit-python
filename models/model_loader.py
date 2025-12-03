 # models/model_loader.py
import onnxruntime as ort
import streamlit as st
from config import Config
from pathlib import Path


class ModelLoader:
    """Handles ONNX model loading with GPU support and smart caching."""

    @staticmethod
    @st.cache_resource(show_spinner="Loading tattoo segmentation model...")
    def load_model(model_path=None):
        """
        Load ONNX model with best available provider (GPU first).
        """
        if model_path is None:
            model_path = Config.ONNX_MODEL_PATH

        if not Path(model_path).exists():
            st.error(f"Model not found:\n`{model_path}`\n\nCheck path in config.py")
            st.stop()

        # Smart provider selection with fallback
        available_providers = ort.get_available_providers()
        if "CUDAExecutionProvider" in available_providers:
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
            provider_name = "CUDA (GPU)"
        else:
            providers = ["CPUExecutionProvider"]
            provider_name = "CPU"

        # Optimized session
        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess_options.intra_op_num_threads = 4
        sess_options.inter_op_num_threads = 4

        try:
            session = ort.InferenceSession(
                str(model_path),
                sess_options=sess_options,
                providers=providers
            )

            input_name = session.get_inputs()[0].name
            output_names = [output.name for output in session.get_outputs()]

            # Success message with celebration
            if "CUDA" in provider_name:
                st.success("GPU Acceleration Enabled! (CUDA)")
            else:
                st.warning("Running on CPU\nInstall `onnxruntime-gpu` for 10× speed boost!")

            st.caption(f"Model: `{Path(model_path).name}` • Provider: `{provider_name}`")

            return session, input_name, output_names

        except Exception as e:
            st.error("Failed to load model")
            st.exception(e)
            st.stop()