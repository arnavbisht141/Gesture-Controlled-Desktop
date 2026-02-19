import torch
import torch.nn.functional as F
from model import GestureClassifier
import os
import json


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "gesture_model.pth")
LABELS_PATH = os.path.join(BASE_DIR, "class_labels.json")


class GesturePredictor:

    def __init__(self):

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        self.class_labels = []
        self.model = None

        self._load_everything()
        
        print("Reloaded labels:", self.class_labels) #################################
    # ------------------------------------------------
    # Load model + labels (Single Source of Truth)
    # ------------------------------------------------
    def _load_everything(self):

        if not os.path.exists(MODEL_PATH):
            print("Model file not found.")
            return

        if not os.path.exists(LABELS_PATH):
            print("Label file not found.")
            return

        # Load labels first
        with open(LABELS_PATH, "r") as f:
            self.class_labels = json.load(f)

        if len(self.class_labels) == 0:
            print("No class labels found.")
            return

        # Build architecture
        input_size = 63
        output_size = len(self.class_labels)

        self.model = GestureClassifier(
            input_size=input_size,
            num_classes=output_size
        ).to(self.device)

        # Load weights
        state_dict = torch.load(MODEL_PATH, map_location=self.device)
        self.model.load_state_dict(state_dict)

        self.model.eval()

        print("Model and labels loaded successfully.")

    # ------------------------------------------------
    # Reload after retrain
    # ------------------------------------------------
    def reload_model(self):
        self._load_everything()

    # ------------------------------------------------
    # Prediction
    # ------------------------------------------------
    def predict(self, feature_vector):

        if self.model is None or len(self.class_labels) == 0:
            return "N/A", 0.0

        with torch.no_grad():

            x = torch.tensor(feature_vector, dtype=torch.float32).to(self.device)
            x = x.unsqueeze(0)

            outputs = self.model(x)
            probs = F.softmax(outputs, dim=1)

            confidence, pred_idx = torch.max(probs, dim=1)

            return (
                self.class_labels[pred_idx.item()],
                confidence.item()
            )


