// API Base URL (Relative paths for seamless Vercel serverless resolution)
const API_URL = "";

// Global Application State
let fileData = null;
let profilePoints = [];
let extractedTexts = [];
let motionSteps = [];
let currentStepIndex = 0;

// Viewport Scaling Cache
let cadViewport = { scale: 1, offsetZ: 0, offsetX: 0 };
let simViewport = { scale: 1, offsetZ: 0, offsetX: 0 };

// DOM Element Bindings
const dropZone = document.getElementById("drop-zone");
const fileInput = document.getElementById("file-input");
const btnBrowse = document.getElementById("btn-browse");
const fileNameLabel = document.getElementById("file-name");
const apiStatus = document.getElementById("api-status");

const comboMaterial = document.getElementById("material-select");
const comboMachine = document.getElementById("machine-select");
const spinStockDia = document.getElementById("stock-dia");
const spinStockLen = document.getElementById("stock-len");

const btnGenerate = document.getElementById("btn-generate");
const btnDownload = document.getElementById("btn-download");
const gcodeArea = document.getElementById("gcode-area");
const diagList = document.getElementById("diag-list");

const cadCanvas = document.getElementById("cad-canvas");
const simCanvas = document.getElementById("sim-canvas");
const simSlider = document.getElementById("sim-slider");
const btnSimPrev = document.getElementById("sim-prev");
const btnSimNext = document.getElementById("sim-next");
const simStepLabel = document.getElementById("sim-step-label");
const tabBtns = document.querySelectorAll(".tab-btn");
const tabContents = document.querySelectorAll(".tab-content");

// Initialize listeners
document.addEventListener("DOMContentLoaded", () => {
  checkApiHealth();
  setupDragAndDrop();
  setupTabControls();
  setupSimulationListeners();
  
  btnBrowse.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", handleFileSelection);
  btnGenerate.addEventListener("click", runGCodeEngine);
  btnDownload.addEventListener("click", exportNCFile);
});

// Check API Health
async function checkApiHealth() {
  try {
    const res = await fetch(`${API_URL}/api/health`);
    const data = await res.json();
    if (data.status === "healthy") {
      apiStatus.classList.remove("disconnected");
      apiStatus.innerHTML = `<span class="indicator"></span> Connected / कनेक्टेड`;
    }
  } catch (err) {
    apiStatus.classList.add("disconnected");
    apiStatus.innerHTML = `<span class="indicator"></span> Offline / ऑफलाइन`;
  }
}

// Drag & Drop Setup
function setupDragAndDrop() {
  dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("dragover");
  });

  dropZone.addEventListener("dragleave", () => {
    dropZone.classList.remove("dragover");
  });

  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) {
      processSelectedFile(e.dataTransfer.files[0]);
    }
  });
}

function handleFileSelection(e) {
  if (e.target.files.length > 0) {
    processSelectedFile(e.target.files[0]);
  }
}

// Upload and Parse DXF
async function processSelectedFile(file) {
  if (!file.name.toLowerCase().endsWith(".dxf")) {
    alert("Please upload a valid .dxf CAD drawing file!");
    return;
  }

  fileNameLabel.textContent = `Uploading: ${file.name}...`;
  
  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(`${API_URL}/api/upload`, {
      method: "POST",
      body: formData
    });
    
    if (!res.ok) {
      throw new Error(await res.text());
    }

    const data = await res.json();
    if (data.success) {
      fileData = data;
      profilePoints = data.profile_points;
      extractedTexts = data.texts;
      
      fileNameLabel.textContent = `Loaded: ${file.name}`;
      fileNameLabel.style.color = "#27ae60";

      // Setup inputs and activate boxes
      populateSelect(comboMaterial, data.materials);
      populateSelect(comboMachine, data.machines);
      
      if (data.defaults) {
        spinStockDia.value = data.defaults.default_stock_dia || 50.0;
        spinStockLen.value = data.defaults.default_stock_len || 100.0;
      }

      enableSetupInputs();
      
      // Plot DXF layout
      drawCADProfile();
      switchTab("tab-cad");

      // Write warnings/errors into diagnostics
      diagList.innerHTML = "";
      if (data.warnings.length === 0 && data.errors.length === 0) {
        addDiagItem("Drawing parsed cleanly. Configure parameters and click GENERATE.", "info");
      }
      data.warnings.forEach(w => addDiagItem(`⚠️ Gap: ${w}`, "warning"));
      data.errors.forEach(e => addDiagItem(`🛑 Error: ${e}`, "error"));
    }
  } catch (err) {
    fileNameLabel.textContent = "Parse failed.";
    fileNameLabel.style.color = "#e74c3c";
    alert(`Failed to parse DXF drawing: ${err.message}`);
  }
}

function populateSelect(elem, list) {
  elem.innerHTML = "";
  list.forEach(item => {
    const opt = document.createElement("option");
    opt.value = item;
    opt.textContent = item;
    elem.appendChild(opt);
  });
}

function enableSetupInputs() {
  document.getElementById("step-2").classList.remove("disabled");
  document.getElementById("step-3").classList.remove("disabled");
  comboMaterial.removeAttribute("disabled");
  comboMachine.removeAttribute("disabled");
  spinStockDia.removeAttribute("disabled");
  spinStockLen.removeAttribute("disabled");
  btnGenerate.removeAttribute("disabled");
}

// AJAX G-code Generator Endpoint Call
async function runGCodeEngine() {
  if (profilePoints.length < 2) return;

  btnGenerate.setAttribute("disabled", "true");
  btnGenerate.textContent = "Processing...";
  diagList.innerHTML = "";
  addDiagItem("Running strategy planner and generator...", "info");

  const reqBody = {
    profile_points: profilePoints,
    texts: extractedTexts,
    material: comboMaterial.value,
    machine: comboMachine.value,
    stock_dia: parseFloat(spinStockDia.value),
    stock_len: parseFloat(spinStockLen.value)
  };

  try {
    const res = await fetch(`${API_URL}/api/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(reqBody)
    });

    if (!res.ok) {
      throw new Error(await res.text());
    }

    const data = await res.json();
    if (data.success) {
      // 1. Update text displays
      gcodeArea.value = data.gcode;
      btnDownload.removeAttribute("disabled");
      document.getElementById("step-4").classList.remove("disabled");

      // 2. Render diagnostics report
      diagList.innerHTML = "";
      const val = data.validation;
      if (val.safe) {
        addDiagItem("✅ Safe G-Code Generated successfully!", "success");
      } else {
        addDiagItem("🛑 High Safety Risk Detected!", "error");
      }

      val.errors.forEach(e => addDiagItem(`❌ L${e.line}: ${e.message}`, "error"));
      val.warnings.forEach(w => addDiagItem(`⚠️ L${w.line}: ${w.message}`, "warning"));

      // 3. Load motion steps for simulation tab
      motionSteps = data.simulation_steps;
      currentStepIndex = 0;
      
      if (motionSteps.length > 0) {
        simSlider.max = motionSteps.length - 1;
        simSlider.value = 0;
        simSlider.removeAttribute("disabled");
        btnSimPrev.removeAttribute("disabled");
        btnSimNext.removeAttribute("disabled");
        
        // Show plot
        drawSimulationPlot(0);
        switchTab("tab-sim");
      } else {
        resetSimulationControls();
      }
    }
  } catch (err) {
    alert(`Failed to compile G-code: ${err.message}`);
  } finally {
    btnGenerate.removeAttribute("disabled");
    btnGenerate.innerHTML = "⚡ GENERATE G-CODE / जी-कोड बनाएं";
  }
}

// CAD drawing canvas plots
function drawCADProfile() {
  const canvas = cadCanvas;
  const ctx = canvas.getContext("2d");
  
  // Set physical dimensions to avoid stretching
  canvas.width = canvas.parentElement.clientWidth;
  canvas.height = canvas.parentElement.clientHeight;
  
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (profilePoints.length === 0) return;

  // Determine viewport scaling
  const zs = profilePoints.map(p => p[1]);
  const xs = profilePoints.map(p => p[0]);
  
  const minZ = Math.min(...zs);
  const maxZ = Math.max(...zs);
  const maxX = Math.max(...xs);
  
  // Add padding margins
  const pad = 20;
  const spanZ = Math.max(10, maxZ - minZ);
  const spanX = Math.max(10, maxX); // from centerline (X=0) to max radius
  
  const scaleZ = (canvas.width - 2 * pad) / spanZ;
  const scaleX = (canvas.height - 2 * pad) / spanX;
  const scale = Math.min(scaleZ, scaleX);
  
  cadViewport = {
    scale: scale,
    offsetZ: pad - minZ * scale,
    offsetX: canvas.height - pad  // draw with centerline at the bottom or center
  };

  // Adjust Centerline to the middle to show parts symmetrically
  const centerY = canvas.height / 2;
  cadViewport.offsetX = centerY;

  // 1. Draw Centerline
  ctx.strokeStyle = "#34495e";
  ctx.setLineDash([5, 5]);
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(0, centerY);
  ctx.lineTo(canvas.width, centerY);
  ctx.stroke();
  ctx.setLineDash([]); // reset

  // 2. Draw upper profile segments
  ctx.strokeStyle = "#2980b9";
  ctx.lineWidth = 3;
  ctx.beginPath();
  
  profilePoints.forEach((pt, idx) => {
    // Map Z (horizontal) and X (vertical radius)
    const cz = pt[1] * scale + cadViewport.offsetZ;
    const cx = centerY - pt[0] * scale;  // positive X is drawn upwards from centerline
    
    if (idx === 0) {
      ctx.moveTo(cz, cx);
    } else {
      ctx.lineTo(cz, cx);
    }
  });
  ctx.stroke();

  // 3. Draw mirrored symmetrical lower profile for engineering look
  ctx.strokeStyle = "rgba(41, 128, 185, 0.2)";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  profilePoints.forEach((pt, idx) => {
    const cz = pt[1] * scale + cadViewport.offsetZ;
    const cx = centerY + pt[0] * scale;  // negative mirror
    
    if (idx === 0) {
      ctx.moveTo(cz, cx);
    } else {
      ctx.lineTo(cz, cx);
    }
  });
  ctx.stroke();
}

// 2D Web toolpaths simulator renders
function drawSimulationPlot(stepIdx) {
  const canvas = simCanvas;
  const ctx = canvas.getContext("2d");
  
  canvas.width = canvas.parentElement.clientWidth;
  canvas.height = canvas.parentElement.clientHeight - 40; // reserve space for bottom controls
  
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  
  const stockDia = parseFloat(spinStockDia.value);
  const stockLen = parseFloat(spinStockLen.value);
  const chuckZ = -stockLen + 15.0; // chuck limits boundary

  // Set scaling viewport bounds (incorporating stock dimensions)
  const pad = 30;
  const spanZ = Math.max(50, stockLen + 10);
  const spanX = Math.max(25, stockDia + 10);
  
  const scaleZ = (canvas.width - 2 * pad) / spanZ;
  const scaleX = (canvas.height - 2 * pad) / spanX;
  const scale = Math.min(scaleZ, scaleX);
  
  const centerY = canvas.height / 2;
  
  simViewport = {
    scale: scale,
    offsetZ: canvas.width - pad - 10, // align Z=0 close to the right side
    offsetX: centerY
  };

  // 1. Draw Raw Stock (Grey semi-transparent rectangle)
  ctx.fillStyle = "rgba(189, 195, 199, 0.4)";
  ctx.strokeStyle = "#7f8c8d";
  ctx.lineWidth = 1;
  const stockW = stockLen * scale;
  const stockH = stockDia * scale;
  const stockZ = simViewport.offsetZ - stockLen * scale;
  const stockX = centerY - (stockDia / 2) * scale;
  ctx.fillRect(stockZ, stockX, stockW, stockH);
  ctx.strokeRect(stockZ, stockX, stockW, stockH);

  // 2. Draw Chuck zone (red warning lines)
  ctx.fillStyle = "rgba(231, 76, 60, 0.08)";
  ctx.fillRect(0, 0, simViewport.offsetZ + chuckZ * scale, canvas.height);
  ctx.strokeStyle = "#e74c3c";
  ctx.lineWidth = 2;
  ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.moveTo(simViewport.offsetZ + chuckZ * scale, 0);
  ctx.lineTo(simViewport.offsetZ + chuckZ * scale, canvas.height);
  ctx.stroke();
  ctx.setLineDash([]);

  // 3. Draw Centerline
  ctx.strokeStyle = "#34495e";
  ctx.lineWidth = 1;
  ctx.setLineDash([6, 4]);
  ctx.beginPath();
  ctx.moveTo(0, centerY);
  ctx.lineTo(canvas.width, centerY);
  ctx.stroke();
  ctx.setLineDash([]);

  // 4. Draw finished profile outline (Green contour)
  if (profilePoints.length > 1) {
    ctx.strokeStyle = "#27ae60";
    ctx.lineWidth = 2;
    ctx.beginPath();
    profilePoints.forEach((pt, idx) => {
      const cz = simViewport.offsetZ + pt[1] * scale;
      const cx = centerY - pt[0] * scale;
      if (idx === 0) ctx.moveTo(cz, cx);
      else ctx.lineTo(cz, cx);
    });
    ctx.stroke();
  }

  // 5. Draw active toolpath motion lines up to stepIdx
  if (motionSteps.length > 0) {
    let prevPt = { z: 2.0, x: stockDia + 4.0 }; // starting clearance outside stock
    
    for (let k = 0; k <= stepIdx; k++) {
      const step = motionSteps[k];
      const startZ = simViewport.offsetZ + prevPt.z * scale;
      // Note: step.x coordinates from api are diameters. Map to radius space (divide by 2) for drawing.
      const startX = centerY - (prevPt.x / 2) * scale;
      
      const endZ = simViewport.offsetZ + step.z * scale;
      const endX = centerY - (step.x / 2) * scale;
      
      ctx.strokeStyle = step.type === "RAPID" ? "#3498db" : "#e74c3c";
      ctx.lineWidth = step.type === "RAPID" ? 1 : 2;
      ctx.setLineDash(step.type === "RAPID" ? [2, 2] : []);
      
      ctx.beginPath();
      ctx.moveTo(startZ, startX);
      ctx.lineTo(endZ, endX);
      ctx.stroke();
      
      prevPt = { z: step.z, x: step.x };
    }

    // 6. Draw Gold triangle representing cutting tool tip at active step position
    const toolZ = simViewport.offsetZ + prevPt.z * scale;
    const toolX = centerY - (prevPt.x / 2) * scale;
    
    ctx.fillStyle = "#f1c40f";
    ctx.strokeStyle = "#d35400";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(toolZ, toolX);
    ctx.lineTo(toolZ - 12, toolX - 6);
    ctx.lineTo(toolZ - 12, toolX + 6);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }

  // Update bottom text
  simStepLabel.textContent = `Step: ${stepIdx + 1} / ${motionSteps.length} / कदम`;
}

// Tab Switching
function setupTabControls() {
  tabBtns.forEach(btn => {
    btn.addEventListener("click", () => {
      const targetTab = btn.getAttribute("data-tab");
      switchTab(targetTab);
    });
  });
}

function switchTab(tabId) {
  tabBtns.forEach(b => b.classList.remove("active"));
  tabContents.forEach(c => c.classList.remove("active"));
  
  const activeBtn = document.querySelector(`.tab-btn[data-tab="${tabId}"]`);
  const activeContent = document.getElementById(tabId);
  
  if (activeBtn && activeContent) {
    activeBtn.classList.add("active");
    activeContent.classList.add("active");
  }

  // Handle re-drawing on canvas to prevent stretch when swapping views
  if (tabId === "tab-cad") {
    drawCADProfile();
  } else if (tabId === "tab-sim") {
    drawSimulationPlot(currentStepIndex);
  }
}

// Slider / Animation playback controllers
function setupSimulationListeners() {
  simSlider.addEventListener("input", (e) => {
    currentStepIndex = parseInt(e.target.value);
    drawSimulationPlot(currentStepIndex);
  });

  btnSimPrev.addEventListener("click", () => {
    if (currentStepIndex > 0) {
      currentStepIndex--;
      simSlider.value = currentStepIndex;
      drawSimulationPlot(currentStepIndex);
    }
  });

  btnSimNext.addEventListener("click", () => {
    if (currentStepIndex < motionSteps.length - 1) {
      currentStepIndex++;
      simSlider.value = currentStepIndex;
      drawSimulationPlot(currentStepIndex);
    }
  });
}

function resetSimulationControls() {
  simSlider.setAttribute("disabled", "true");
  btnSimPrev.setAttribute("disabled", "true");
  btnSimNext.setAttribute("disabled", "true");
  simStepLabel.textContent = "Step: 0/0 / कदम";
}

// Add diagnostics messages
function addDiagItem(msg, type) {
  const item = document.createElement("div");
  item.className = `diag-item ${type}`;
  item.textContent = msg;
  diagList.appendChild(item);
  diagList.scrollTop = diagList.scrollHeight; // Scroll to bottom
}

// Save G-code locally to .NC tape
function exportNCFile() {
  if (!gcodeArea.value) return;

  const blob = new Blob([gcodeArea.value], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "program.nc";
  document.body.appendChild(a);
  a.click();
  
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
