import { api } from "./api.js";

// Step-by-step calibration. Each step either measures (read_raw → value shown and kept
// under `key`) or calibrates the EZO-EC directly (ec_cal). The last step saves the
// collected values with set_calibration (pH, soil); EC keeps its points on the module.
const WIZARDS = {
  ph: {
    title: "pH electrode",
    steps: [
      { text: "Rinse the electrode with distilled water and put it into pH 7.00 buffer. Wait one minute, then press Measure.",
        measure: "ph", key: "v_at_ph7" },
      { text: "Rinse it again and put it into pH 4.01 buffer. Wait one minute, then press Measure.",
        measure: "ph", key: "v_at_ph4" },
    ],
    check: v => Math.abs(v.v_at_ph4 - v.v_at_ph7) > 0.05 ? null
      : "Both buffers gave almost the same voltage. Check the electrode and the buffer solutions.",
    save: v => ({ ph: { v_at_ph4: v.v_at_ph4, v_at_ph7: v.v_at_ph7 } }),
  },
  soil: {
    title: "Soil moisture sensor",
    steps: [
      { text: "Hold the sensor in the air, clean and dry. Press Measure.", measure: "soil", key: "dry_count" },
      { text: "Put the sensor into a glass of water up to its line. Press Measure.", measure: "soil", key: "wet_count" },
    ],
    check: v => v.dry_count > v.wet_count + 1000 ? null
      : "Dry should read clearly higher than wet. Check the sensor wiring on J11 and measure again.",
    save: v => ({ soil: { dry_count: v.dry_count, wet_count: v.wet_count } }),
  },
  ec: {
    title: "EC probe",
    steps: [
      { text: "Rinse the probe, dry it and hold it in the air. Press Calibrate.", ec: { step: "dry" } },
      { text: "Put the probe into 12 880 µS/cm solution. Press Measure until the value is steady, then Calibrate.",
        measure: "ec", ec: { step: "low", value: 12880 } },
      { text: "Rinse the probe and put it into 80 000 µS/cm solution. Press Measure until the value is steady, then Calibrate.",
        measure: "ec", ec: { step: "high", value: 80000 } },
    ],
  },
};

let _getDeviceId = null;
let _wiz = null;      // active wizard
let _i = 0;           // step index
let _values = {};
let _busy = false;

const $ = id => document.getElementById(id);

export function initCalibration(getDeviceId) {
  _getDeviceId = getDeviceId;
  $("btn-cal-start").addEventListener("click", start);
  $("btn-cal-measure").addEventListener("click", measure);
  $("btn-cal-next").addEventListener("click", next);
  $("btn-cal-cancel").addEventListener("click", stop);
}

function start() {
  if (!_getDeviceId()) return;
  _wiz = WIZARDS[$("cal-sensor").value];
  $("cal-done").textContent = "";
  _i = 0;
  _values = {};
  $("cal-start").classList.add("hidden");
  $("cal-wizard").classList.remove("hidden");
  render();
}

function stop() {
  _wiz = null;
  $("cal-wizard").classList.add("hidden");
  $("cal-start").classList.remove("hidden");
}

function render(msg = "", type = "") {
  const step = _wiz.steps[_i];
  $("cal-title").textContent = `${_wiz.title} · step ${_i + 1} of ${_wiz.steps.length}`;
  $("cal-text").textContent = step.text;
  $("btn-cal-measure").classList.toggle("hidden", !step.measure);
  const last = _i === _wiz.steps.length - 1;
  $("btn-cal-next").textContent = step.ec ? "Calibrate" : last ? "Save" : "Next";
  $("btn-cal-next").disabled = !!step.key && _values[step.key] === undefined;
  status(msg, type);
}

function status(msg, type = "") {
  $("cal-status").className = type;
  $("cal-status").textContent = msg;
}

// Send one command and wait for the hub's answer; throws with a readable message.
async function ask(action, params) {
  _busy = true;
  try {
    const { id } = await api.command(_getDeviceId(), action, params);
    const st = await api.waitForAck(id, 30_000);
    if (!st.acked) throw new Error("The hub didn't answer. Calibration needs the hub online, on mains power.");
    if (!st.result || st.result.ok === false) throw new Error((st.result && st.result.error) || "no result");
    return st.result;
  } finally {
    _busy = false;
  }
}

function show(sensor, r) {
  if (sensor === "ph") return `${r.v.toFixed(3)} V`;
  if (sensor === "soil") return `raw value ${r.raw}`;
  return `${Math.round(r.ec_us).toLocaleString()} µS/cm`;
}

async function measure() {
  if (_busy) return;
  const step = _wiz.steps[_i];
  status("Measuring…", "pending");
  try {
    const r = await ask("read_raw", { sensor: step.measure });
    if (step.key) _values[step.key] = step.measure === "ph" ? r.v : r.raw;
    render(`Measured: ${show(step.measure, r)}`, "ok");
  } catch (e) {
    status(e.message, "err");
  }
}

async function next() {
  if (_busy) return;
  const step = _wiz.steps[_i];
  const last = _i === _wiz.steps.length - 1;
  try {
    if (step.ec) {
      status("Calibrating…", "pending");
      await ask("ec_cal", step.ec);
    }
    if (!last) {
      _i += 1;
      return render(step.ec ? "Point saved on the EC module." : "", "ok");
    }
    if (_wiz.save) {
      const problem = _wiz.check(_values);
      if (problem) return status(problem, "err");
      status("Saving…", "pending");
      await ask("set_calibration", _wiz.save(_values));
    }
    const title = _wiz.title;
    stop();
    $("cal-done").textContent = `${title}: calibration saved.`;
  } catch (e) {
    status(e.message, "err");
  }
}
