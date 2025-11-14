from inference.preprocessor import ImagePreprocessor


class SegmentationInference:
    """Handles segmentation model inference."""
    
    def __init__(self, session, input_name, output_names):
        """
        Initialize segmentation inference.
        
        Args:
            session: ONNX runtime session
            input_name (str): Model input name
            output_names (list): Model output names
        """
        self.session = session
        self.input_name = input_name
        self.output_names = output_names
        self.preprocessor = ImagePreprocessor()
    
    def run_inference(self, img):
        """
        Run segmentation inference on image.
        
        Args:
            img (np.ndarray): Input image in BGR format
            
        Returns:
            dict: Dictionary containing inference results
        """
        # Preprocess
        input_tensor, scale, orig_size, padded_size = self.preprocessor.preprocess_image(img)
        
        # Run inference
        outputs = self.session.run(
            self.output_names, 
            {self.input_name: input_tensor}
        )
        
        # Extract outputs
        dets = outputs[0][0] if len(outputs) > 0 else None
        masks = outputs[2][0] if len(outputs) > 2 else None
        
        return {
            'detections': dets,
            'masks': masks,
            'scale': scale,
            'orig_size': orig_size,
            'padded_size': padded_size
        }
