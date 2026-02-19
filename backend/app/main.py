from gesture_engine import GestureEngine

if __name__ == "__main__":
    engine = GestureEngine()
    engine.run()

# import torch
# from model import GestureClassifier

# model = GestureClassifier(num_classes=5)
# torch.save(model.state_dict(), "gesture_model.pth")
