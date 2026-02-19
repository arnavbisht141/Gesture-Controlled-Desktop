import os
import json
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.model_selection import train_test_split

from model import GestureClassifier


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "..", "data")
MODEL_PATH = os.path.join(BASE_DIR, "gesture_model.pth")
LABELS_PATH = os.path.join(BASE_DIR, "class_labels.json")


# ---------------------------------------------------------
# Load Dataset
# ---------------------------------------------------------
def load_dataset():
    X = []
    y = []
    class_labels = []

    if not os.path.exists(DATA_DIR):
        return np.array([]), np.array([]), []

    gesture_folders = [
        folder for folder in os.listdir(DATA_DIR)
        if os.path.isdir(os.path.join(DATA_DIR, folder))
        and not folder.startswith("_deleted_")
    ]

    gesture_folders.sort()

    for idx, gesture in enumerate(gesture_folders):
        class_labels.append(gesture)
        folder_path = os.path.join(DATA_DIR, gesture)

        for file in os.listdir(folder_path):
            if file.endswith(".npy"):
                file_path = os.path.join(folder_path, file)
                sample = np.load(file_path)
                X.append(sample)
                y.append(idx)

    return np.array(X), np.array(y), class_labels


# ---------------------------------------------------------
# Train Model
# ---------------------------------------------------------
def train_model(epochs=30, batch_size=32, lr=0.001):

    X, y, class_labels = load_dataset()

    if len(class_labels) == 0:
        print("No classes found. Skipping training.")
        return 0.0, []

    if len(X) == 0:
        print("No training samples found.")
        return 0.0, class_labels

    # Handle single-class case
    if len(class_labels) == 1:
        print("Only one class detected. Skipping training.")
        _save_labels(class_labels)
        return 1.0, class_labels

    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    model = GestureClassifier(
        input_size=63,
        num_classes=len(class_labels)
    ).to(device)

    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    train_dataset = TensorDataset(
        torch.tensor(X_train, dtype=torch.float32),
        torch.tensor(y_train, dtype=torch.long)
    )

    val_dataset = TensorDataset(
        torch.tensor(X_val, dtype=torch.float32),
        torch.tensor(y_val, dtype=torch.long)
    )

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size)

    # --------------------------
    # Training Loop
    # --------------------------
    for epoch in range(epochs):
        model.train()
        total_loss = 0

        for inputs, labels in train_loader:
            inputs, labels = inputs.to(device), labels.to(device)

            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            total_loss += loss.item()

        print(f"Epoch [{epoch+1}/{epochs}] Loss: {total_loss:.4f}")

    # --------------------------
    # Validation Accuracy
    # --------------------------
    model.eval()
    correct = 0
    total = 0

    with torch.no_grad():
        for inputs, labels in val_loader:
            inputs, labels = inputs.to(device), labels.to(device)
            outputs = model(inputs)

            _, predicted = torch.max(outputs, 1)

            total += labels.size(0)
            correct += (predicted == labels).sum().item()

    accuracy = correct / total if total > 0 else 0.0
    print(f"Validation Accuracy: {accuracy:.4f}")

    # --------------------------
    # Save Model + Labels
    # --------------------------
    torch.save(model.state_dict(), MODEL_PATH)
    _save_labels(class_labels)

    print("Model and labels saved successfully.")

    return accuracy, class_labels


# ---------------------------------------------------------
# Save Labels Helper
# ---------------------------------------------------------
def _save_labels(class_labels):
    with open(LABELS_PATH, "w") as f:
        json.dump(class_labels, f)


# ---------------------------------------------------------
if __name__ == "__main__":
    train_model()

