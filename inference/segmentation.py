# inference/segmentation.py
import numpy as np
import streamlit as st
from inference.preprocessor import ImagePreprocessor


class SegmentationInference:
    def __init__(self, session, input_name, output_names):
        self.session = session
        self.input_name = input_name
        # output_names not used here, but kept for compatibility

    def run_inference(self, img_bgr):
        # Stable hash so cache works correctly
        img_hash = hash(img_bgr.tobytes())

        @st.cache_data(show_spinner=False)
        def _run(_hash):
            # 1. Preprocess
            prep = ImagePreprocessor.preprocess_image(img_bgr)

            # 2. Run model
            outputs = self.session.run(None, {self.input_name: prep['tensor']})

            # 3.outputs[0] → detections (1, N, 5)
            #   outputs[1] → labels      (1, N)
            #   outputs[2] → masks       (1, N, 640, 640)
            dets  = outputs[0][0]   # shape (N, 5)
            masks = outputs[2][0]   # shape (N, 640, 640)

            # 4. Confidence filtering
            before = len(dets)
            keep = dets[:, 4] > 0.1                     # score is column 4
            dets  = dets[keep]
            masks = masks[keep]

            print(f"RTMDet → {before} raw → {len(dets)} kept (conf > 0.1)")

            # 5. Return result
            return {
                'detections': dets if len(dets) > 0 else None,
                'masks':      masks if len(masks) > 0 else None,
                'scale':      prep['scale'],
                'orig_size':  prep['orig_size'],
                'padded_size': prep['padded_size'],
            }

        return _run(img_hash)