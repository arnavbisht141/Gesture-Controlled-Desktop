let ws;
let lastClassList = [];
let currentMappings = {};
let lastStableGestures = [];
let gestureConfidenceMap = {};

const connectionStatus = document.getElementById("connectionStatus");
const stableDisplay = document.getElementById("stableDisplay");
const rawDisplay = document.getElementById("rawDisplay");

const gestureInput = document.getElementById("gestureInput");
const startBtn = document.getElementById("startRecordBtn");
const stopBtn = document.getElementById("stopRecordBtn");
const retrainBtn = document.getElementById("retrainBtn");
const modelStatus = document.getElementById("modelStatus");

const retrainStatus = document.getElementById("retrainStatus");
const gestureList = document.getElementById("gestureList");
const videoFeed = document.getElementById("videoFeed");

const recordDot = document.getElementById("recordDot");
const recordStatusText = document.getElementById("recordStatusText");
const recordBar = document.getElementById("recordBar");
const overlay = document.getElementById("loadingOverlay");
const overlayCard = document.getElementById("overlayCard");

const AVAILABLE_ACTIONS = [
    { value: "", label: "No Action" },

    { value: "alt_tab", label: "Switch Window (Alt+Tab)" },
    { value: "pause_play", label: "Play / Pause" },
    { value: "volume_up", label: "Volume Up" },
    { value: "volume_down", label: "Volume Down" },
    { value: "next_track", label: "Next Track" },
    { value: "previous_track", label: "Previous Track" },

    { value: "minimize_window", label: "Minimize Window" },
    { value: "maximize_window", label: "Maximize Window" },
    { value: "close_window", label: "Close Window" },
    { value: "snap_left", label: "Snap Left" },
    { value: "snap_right", label: "Snap Right" },

    { value: "new_tab", label: "New Tab" },
    { value: "close_tab", label: "Close Tab" },
    { value: "next_tab", label: "Next Tab" },
    { value: "previous_tab", label: "Previous Tab" },

    { value: "mouse_left_click", label: "Mouse Click" },
    { value: "mouse_right_click", label: "Right Click" },
    { value: "mouse_double_click", label: "Double Click" },
    { value: "scroll_up", label: "Scroll Up" },
    { value: "scroll_down", label: "Scroll Down" },

    { value: "lock_screen", label: "Lock Screen" },
    { value: "open_task_manager", label: "Open Task Manager" },
    { value: "screenshot", label: "Take Screenshot" },
    { value: "open_explorer", label: "Open Explorer" },
    { value: "open_browser", label: "Open Browser" }
];


let isRecording = false;
let isRetraining = false;

gestureList.innerHTML = "<div class='text-zinc-500'>Loading...</div>";

function updateButtonStates() {
    startBtn.disabled = isRecording;
    stopBtn.disabled = !isRecording;
    retrainBtn.disabled = isRetraining || isRecording;

    startBtn.classList.toggle("opacity-50", isRecording);
    stopBtn.classList.toggle("opacity-50", !isRecording);
    retrainBtn.classList.toggle("opacity-50", retrainBtn.disabled);
}

async function loadMappings() {
    const response = await fetch("/mappings");
    currentMappings = await response.json();
}

function updateModelStatus(status) {
    modelStatus.className =
        "px-3 py-1 rounded-full text-sm transition-all duration-300";

    if (status === "ready") {
        modelStatus.innerText = "Model: Ready";
        modelStatus.classList.add("bg-emerald-600");
    } else if (status === "needs_retrain") {
        modelStatus.innerText = "Model: Needs Retrain";
        modelStatus.classList.add("bg-yellow-500");
    } else {
        modelStatus.innerText = "Model: Not Trained";
        modelStatus.classList.add("bg-red-600");
    }
}

function renderGestureCards(data) {
    gestureList.innerHTML = "";

    if (!data.classes || data.classes.length === 0) {
        gestureList.innerHTML =
            "<div class='text-zinc-500'>No gestures available</div>";
        return;
    }

    data.classes.forEach(g => {

        const card = document.createElement("div");
        card.dataset.gesture = g;
        card.className =
            "bg-zinc-800 rounded-xl p-3 space-y-3 shadow-md border border-zinc-700 transition-all duration-200";

        const header = document.createElement("div");
        header.className = "flex justify-between items-center";

        const title = document.createElement("div");
        title.className = "text-zinc-200 font-medium text-sm";
        title.innerText = g;

        const sampleCount =
            data.sample_counts && data.sample_counts[g]
                ? data.sample_counts[g]
                : 0;

        const sampleChip = document.createElement("div");
        sampleChip.className =
            "text-xs px-2 py-1 rounded-full bg-zinc-700 text-zinc-300";
        sampleChip.innerText = `${sampleCount} samples`;

        header.appendChild(title);
        header.appendChild(sampleChip);

        const barContainer = document.createElement("div");
        barContainer.className =
            "w-full h-2 bg-zinc-700 rounded-full overflow-hidden";

        const barFill = document.createElement("div");
        barFill.className =
            "h-full bg-red-500 transition-all duration-200 ease-out";
        barFill.style.width = "0%";

        barContainer.appendChild(barFill);
        card._confidenceBar = barFill;

        const select = document.createElement("select");
        select.className =
            "w-full bg-zinc-900 border border-zinc-700 rounded-md px-2 py-1 text-xs focus:outline-none focus:border-emerald-500";

        AVAILABLE_ACTIONS.forEach(action => {
            const option = document.createElement("option");
            option.value = action.value;
            option.innerText = action.label;
            select.appendChild(option);
        });

        select.value = currentMappings[g] || "";

        select.onchange = async () => {
            await fetch("/set-mapping", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    gesture_name: g,
                    action_name: select.value
                })
            });
            currentMappings[g] = select.value;
        };

        const deleteBtn = document.createElement("button");
        deleteBtn.innerText = "Delete";
        deleteBtn.className =
            "text-xs bg-red-600 hover:bg-red-500 transition rounded-md px-2 py-1";

        deleteBtn.onclick = async () => {
            if (!confirm(`Delete gesture "${g}"?`)) return;

            const response = await fetch("/delete-gesture", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ gesture_name: g })
            });

            const result = await response.json();
            alert(`Deleted. Accuracy: ${(result.accuracy * 100).toFixed(2)}%`);

            await loadMappings();
        };

        card.appendChild(header);
        card.appendChild(barContainer);
        card.appendChild(select);
        card.appendChild(deleteBtn);

        gestureList.appendChild(card);
    });
}

async function connectWebSocket() {
    await loadMappings();

    ws = new WebSocket("ws://127.0.0.1:8000/ws");

    ws.onopen = () => {
        connectionStatus.innerText = "Connected";
        connectionStatus.classList.replace("bg-red-600", "bg-emerald-600");
    };

    ws.onclose = () => {
        connectionStatus.innerText = "Disconnected";
        connectionStatus.classList.replace("bg-emerald-600", "bg-red-600");
        setTimeout(connectWebSocket, 2000);
    };

    ws.onerror = () => ws.close();

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);

        updateModelStatus(data.model_status);

        if (data.frame) {
            videoFeed.src = "data:image/jpeg;base64," + data.frame;
        }

        const stable = data.stable_predictions.filter(x => x);

        if (JSON.stringify(stable) !== JSON.stringify(lastStableGestures)) {

            lastStableGestures.forEach(prev => {
                const card = document.querySelector(`[data-gesture="${prev}"]`);
                if (card)
                    card.classList.remove("ring-2", "ring-emerald-500");
            });

            stable.forEach(active => {
                const card = document.querySelector(`[data-gesture="${active}"]`);
                if (card)
                    card.classList.add("ring-2", "ring-emerald-500");
            });

            lastStableGestures = stable;
        }

        stableDisplay.innerText =
            stable.length ? stable.join(" | ") : "—";

        rawDisplay.innerHTML = "";
        gestureConfidenceMap = {};

        data.raw_predictions.forEach(pred => {
            const label = pred[0];
            const confidence = pred[1];
            gestureConfidenceMap[label] = confidence;

            const div = document.createElement("div");
            div.innerText = `${label} — ${(confidence * 100).toFixed(1)}%`;
            rawDisplay.appendChild(div);
        });

        data.classes.forEach(g => {
            const card = document.querySelector(`[data-gesture="${g}"]`);
            if (!card || !card._confidenceBar) return;

            const confidence = gestureConfidenceMap[g] || 0;
            const percent = confidence * 100;

            card._confidenceBar.style.width = percent + "%";

            card._confidenceBar.className =
                "h-full transition-all duration-200 ease-out";

            if (confidence > 0.9)
                card._confidenceBar.classList.add("bg-emerald-500");
            else if (confidence > 0.75)
                card._confidenceBar.classList.add("bg-yellow-500");
            else if (confidence > 0.5)
                card._confidenceBar.classList.add("bg-orange-500");
            else
                card._confidenceBar.classList.add("bg-red-500");
        });

        isRecording = data.record_mode;
        updateButtonStates();

        if (isRecording) {
            recordDot.classList.remove("opacity-0");
            recordDot.classList.add("animate-pulse");
            recordStatusText.innerText =
                `Recording ${data.collected} / ${data.target}`;
            recordBar.style.width =
                ((data.collected / data.target) * 100) + "%";
        } else {
            recordDot.classList.add("opacity-0");
            recordDot.classList.remove("animate-pulse");
            recordStatusText.innerText = "Not recording";
            recordBar.style.width = "0%";
        }

        if (JSON.stringify(data.classes) !== JSON.stringify(lastClassList)) {
            renderGestureCards(data);
            lastClassList = data.classes || [];
        }
    };
}

connectWebSocket();

startBtn.onclick = async () => {
    const name = gestureInput.value.trim();
    if (!name || isRecording) return;

    await fetch("/start-record", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            gesture_name: name,
            samples: 300
        })
    });

    gestureInput.value = "";
};

stopBtn.onclick = async () => {
    if (!isRecording) return;
    await fetch("/stop-record", { method: "POST" });
};

retrainBtn.onclick = async () => {
    if (isRetraining || isRecording) return;

    isRetraining = true;
    updateButtonStates();

    if (overlay) {
        overlay.classList.remove("opacity-0", "pointer-events-none");
        overlayCard.classList.remove("scale-95");
        overlayCard.classList.add("scale-100");
    }

    const response = await fetch("/retrain", { method: "POST" });
    const data = await response.json();

    retrainStatus.innerText =
        `Accuracy: ${(data.accuracy * 100).toFixed(2)}%`;

    if (overlay) {
        overlay.classList.add("opacity-0");
        overlayCard.classList.add("scale-95");
        setTimeout(() => {
            overlay.classList.add("pointer-events-none");
        }, 300);
    }

    isRetraining = false;
    updateButtonStates();
};
