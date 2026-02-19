import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import time
import os
import threading
from collections import deque
import base64

from mapping_manager import MappingManager
from classifier import GesturePredictor
from action_executor import ActionExecutor


BASE_DIR = os.path.dirname(os.path.abspath(__file__))          # backend/app
PROJECT_ROOT = os.path.dirname(BASE_DIR)                       # backend
STATIC_DIR = os.path.join(BASE_DIR, "static")                  # backend/app/static
DATA_DIR = os.path.join(PROJECT_ROOT, "data")                  # backend/data

print("DATA_DIR:", DATA_DIR)


class GestureEngine:

    def __init__(self, model_path="hand_landmarker.task", camera_index=0):

        self.lock = threading.Lock()

        self.cap = cv2.VideoCapture(camera_index)
        if not self.cap.isOpened():
            raise RuntimeError("Could not open webcam.")

        self.predictor = GesturePredictor()
        self.execution_enabled = True

        self.mapping_manager = MappingManager()
        self.executor = ActionExecutor(self.mapping_manager)

        # Stability buffers
        self.prediction_buffers = [deque(maxlen=10), deque(maxlen=10)]
        self.stable_predictions = [None, None]
        self.raw_predictions = []

        # Hold + debounce
        self.hold_start_times = [None, None]
        self.required_hold_time = 0.6
        self.debounce_window = 0.8
        self.last_executed = [None, None]
        self.last_executed_time = [0, 0]

        self.confidence_threshold = 0.85
        self.majority_threshold = 7

        # Recording
        self.record_mode = False
        self.record_label = None
        self.samples_to_collect = 300
        self.collected_count = 0

        self.latest_frame = None
        self.latest_result = None

        base_options = python.BaseOptions(model_asset_path=model_path)

        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.LIVE_STREAM,
            num_hands=2,
            min_hand_detection_confidence=0.7,
            min_tracking_confidence=0.7,
            result_callback=self._callback
        )

        self.detector = vision.HandLandmarker.create_from_options(options)

    # ------------------------------------------------

    def start_recording(self, gesture_name, samples=300):
        with self.lock:
            self.record_mode = True
            self.record_label = gesture_name
            self.samples_to_collect = samples
            self.collected_count = 0

    def stop_recording(self):
        with self.lock:
            self.record_mode = False
            self.collected_count = 0

    def reload_model(self):
        with self.lock:
            if self.predictor:
                self.predictor.reload_model()
            else:
                self.predictor = GesturePredictor()

    # ------------------------------------------------

    def normalize_landmarks(self, landmarks):
        coords = np.array([[lm.x, lm.y, lm.z] for lm in landmarks])
        coords -= coords[0]
        max_distance = np.max(np.linalg.norm(coords, axis=1))
        if max_distance > 0:
            coords /= max_distance
        return coords.flatten()

    def save_sample(self, feature_vector, label):
        folder = os.path.join(DATA_DIR, label)
        os.makedirs(folder, exist_ok=True)
        count = len(os.listdir(folder))
        np.save(os.path.join(folder, f"sample_{count+1}.npy"), feature_vector)

    def get_encoded_frame(self):
        if self.latest_frame is None:
            return None
        frame = cv2.resize(self.latest_frame, (640, 480))
        _, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 65])
        return base64.b64encode(buffer).decode("utf-8")

    # ------------------------------------------------

    def _callback(self, result, output_image, timestamp_ms):

        with self.lock:

            self.latest_result = result
            self.raw_predictions = []

            if not result.hand_landmarks:
                self.stable_predictions = [None, None]
                self.prediction_buffers = [deque(maxlen=10), deque(maxlen=10)]
                self.hold_start_times = [None, None]
                return

            for idx, hand_landmarks in enumerate(result.hand_landmarks):

                normalized = self.normalize_landmarks(hand_landmarks)

                # Recording
                if self.record_mode:
                    self.save_sample(normalized, self.record_label)
                    self.collected_count += 1

                    if self.collected_count >= self.samples_to_collect:
                        self.record_mode = False
                        self.collected_count = 0
                    continue

                # Prediction
                label, confidence = self.predictor.predict(normalized)
                self.raw_predictions.append((label, confidence))

                self.prediction_buffers[idx].append(label)

                if confidence <= self.confidence_threshold:
                    self.hold_start_times[idx] = None
                    self.stable_predictions[idx] = None
                    continue

                if self.prediction_buffers[idx].count(label) < self.majority_threshold:
                    continue

                now = time.time()

                # New stable candidate
                if self.stable_predictions[idx] != label:
                    self.stable_predictions[idx] = label
                    self.hold_start_times[idx] = now
                    continue

                hold_start = self.hold_start_times[idx] or now
                hold_time = now - hold_start

                if hold_time < self.required_hold_time:
                    continue

                if not self.execution_enabled:
                    continue

                if (
                    self.last_executed[idx] != label or
                    now - self.last_executed_time[idx] > self.debounce_window
                ):
                    self.executor.execute(label)
                    self.last_executed[idx] = label
                    self.last_executed_time[idx] = now

    # ------------------------------------------------

    def run(self):

        while True:
            ret, frame = self.cap.read()
            if not ret:
                break

            self.latest_frame = frame.copy()

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb
            )

            self.detector.detect_async(mp_image, int(time.time() * 1000))

            cv2.imshow("Gesture Engine", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        self.cap.release()
        cv2.destroyAllWindows()


# import cv2
# import numpy as np
# import mediapipe as mp
# from mediapipe.tasks import python
# from mediapipe.tasks.python import vision
# import time
# import os
# import threading
# from collections import deque
# import base64

# from mapping_manager import MappingManager
# from classifier import GesturePredictor
# from action_executor import ActionExecutor


# BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# DATA_DIR = os.path.join(BASE_DIR, "..", "data")


# class GestureEngine:

#     def __init__(self, model_path="hand_landmarker.task", camera_index=0):

#         self.lock = threading.Lock()

#         # Webcam
#         self.cap = cv2.VideoCapture(camera_index)
#         if not self.cap.isOpened():
#             raise RuntimeError("Could not open webcam.")

#         # ML Predictor
#         self.predictor = GesturePredictor()

#         # Mapping + Executor
#         self.mapping_manager = MappingManager()
#         self.executor = ActionExecutor(self.mapping_manager)

#         # Stability Buffers
#         self.prediction_buffers = [deque(maxlen=10), deque(maxlen=10)]
#         self.stable_predictions = [None, None]
#         self.raw_predictions = []

#         # Hold + Debounce
#         self.hold_start_times = [None, None]
#         self.required_hold_time = 0.6
#         self.debounce_window = 0.8
#         self.last_executed = [None, None]
#         self.last_executed_time = [0, 0]

#         # Confidence / Majority
#         self.confidence_threshold = 0.85
#         self.majority_threshold = 7

#         # Recording
#         self.record_mode = False
#         self.record_label = None
#         self.samples_to_collect = 300
#         self.collected_count = 0

#         # Frame streaming
#         self.latest_frame = None
#         self.latest_result = None

#         # MediaPipe Setup
#         base_options = python.BaseOptions(model_asset_path=model_path)

#         options = vision.HandLandmarkerOptions(
#             base_options=base_options,
#             running_mode=vision.RunningMode.LIVE_STREAM,
#             num_hands=2,
#             min_hand_detection_confidence=0.7,
#             min_tracking_confidence=0.7,
#             result_callback=self._callback
#         )

#         self.detector = vision.HandLandmarker.create_from_options(options)

#     # ------------------------------------------------
#     # Recording Controls
#     # ------------------------------------------------
#     def start_recording(self, gesture_name, samples=300):
#         with self.lock:
#             self.record_mode = True
#             self.record_label = gesture_name
#             self.samples_to_collect = samples
#             self.collected_count = 0

#     def stop_recording(self):
#         with self.lock:
#             self.record_mode = False
#             self.collected_count = 0

#     # ------------------------------------------------
#     # Reload Model Safely
#     # ------------------------------------------------
#     def reload_model(self):
#         with self.lock:
#             self.predictor.reload_model()

#     # ------------------------------------------------
#     # Normalize Landmarks
#     # ------------------------------------------------
#     def normalize_landmarks(self, landmarks):
#         coords = np.array([[lm.x, lm.y, lm.z] for lm in landmarks])
#         coords -= coords[0]
#         max_distance = np.max(np.linalg.norm(coords, axis=1))
#         if max_distance > 0:
#             coords /= max_distance
#         return coords.flatten()

#     # ------------------------------------------------
#     # Save Training Sample
#     # ------------------------------------------------
#     def save_sample(self, feature_vector, label):
#         folder = os.path.join(DATA_DIR, label)
#         os.makedirs(folder, exist_ok=True)
#         count = len(os.listdir(folder))
#         np.save(os.path.join(folder, f"sample_{count+1}.npy"), feature_vector)

#     # ------------------------------------------------
#     # Encode Frame for WebSocket
#     # ------------------------------------------------
#     def get_encoded_frame(self):
#         if self.latest_frame is None:
#             return None

#         frame = cv2.resize(self.latest_frame, (640, 480))
#         _, buffer = cv2.imencode(
#             ".jpg", frame,
#             [int(cv2.IMWRITE_JPEG_QUALITY), 65]
#         )
#         return base64.b64encode(buffer).decode("utf-8")

#     # ------------------------------------------------
#     # MediaPipe Callback
#     # ------------------------------------------------
#     def _callback(self, result, output_image, timestamp_ms):

#         with self.lock:

#             self.latest_result = result
#             self.raw_predictions = []

#             if not result.hand_landmarks:
#                 self.stable_predictions = [None, None]
#                 self.prediction_buffers = [
#                     deque(maxlen=10),
#                     deque(maxlen=10)
#                 ]
#                 self.hold_start_times = [None, None]
#                 return

#             for idx, hand_landmarks in enumerate(result.hand_landmarks):

#                 normalized = self.normalize_landmarks(hand_landmarks)

#                 # ---------------- RECORDING ----------------
#                 if self.record_mode:
#                     self.save_sample(normalized, self.record_label)
#                     self.collected_count += 1

#                     if self.collected_count >= self.samples_to_collect:
#                         self.record_mode = False
#                         self.collected_count = 0
#                     continue

#                 # ---------------- PREDICTION ----------------
#                 label, confidence = self.predictor.predict(normalized)
#                 self.raw_predictions.append((label, confidence))

#                 self.prediction_buffers[idx].append(label)

#                 # ---------------- CONFIDENCE CHECK ----------------
#                 if confidence < self.confidence_threshold:
#                     self.hold_start_times[idx] = None
#                     self.stable_predictions[idx] = None
#                     continue

#                 # ---------------- MAJORITY CHECK ----------------
#                 if self.prediction_buffers[idx].count(label) < self.majority_threshold:
#                     continue

#                 now = time.time()

#                 # New stable candidate
#                 if self.stable_predictions[idx] != label:
#                     self.stable_predictions[idx] = label
#                     self.hold_start_times[idx] = now
#                     continue

#                 # Hold duration
#                 hold_start = self.hold_start_times[idx] or now
#                 hold_time = now - hold_start

#                 if hold_time < self.required_hold_time:
#                     continue

#                 # Debounce
#                 if (
#                     self.last_executed[idx] == label and
#                     now - self.last_executed_time[idx] < self.debounce_window
#                 ):
#                     continue

#                 # ---------------- EXECUTE ----------------
#                 self.executor.execute(label)
#                 self.last_executed[idx] = label
#                 self.last_executed_time[idx] = now

#     # ------------------------------------------------
#     # Main Loop
#     # ------------------------------------------------
#     def run(self):

#         while True:
#             ret, frame = self.cap.read()
#             if not ret:
#                 break

#             self.latest_frame = frame.copy()

#             rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#             mp_image = mp.Image(
#                 image_format=mp.ImageFormat.SRGB,
#                 data=rgb
#             )

#             self.detector.detect_async(
#                 mp_image,
#                 int(time.time() * 1000)
#             )

#             # Draw landmarks
#             if self.latest_result and self.latest_result.hand_landmarks:
#                 for hand in self.latest_result.hand_landmarks:
#                     for lm in hand:
#                         h, w, _ = frame.shape
#                         cx, cy = int(lm.x * w), int(lm.y * h)
#                         cv2.circle(frame, (cx, cy), 3, (0, 255, 0), -1)

#             cv2.imshow("Gesture Engine", frame)

#             if cv2.waitKey(1) & 0xFF == ord("q"):
#                 break

#         self.cap.release()
#         cv2.destroyAllWindows()


