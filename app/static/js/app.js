window.__appScriptLoaded = true;
const profileSummary = document.getElementById("profileSummary");
const trainSummary = document.getElementById("trainSummary");
window.__appDomState = { profileSummary: !!profileSummary, trainSummary: !!trainSummary };

const mapFields = ["region", "month", "weekday", "hour", "road_type", "year", "date"];

function byId(id) {
  return document.getElementById(id);
}

function jsonPretty(obj) {
  return JSON.stringify(obj, null, 2);
}

function statusClass(status) {
  if (status === "SAFE") return "status-safe";
  if (status === "WARNING") return "status-warning";
  return "status-review";
}

function setBusy(buttonId, busy, busyText, normalText) {
  const btn = byId(buttonId);
  if (!btn) return;
  btn.disabled = busy;
  btn.textContent = busy ? busyText : normalText;
}

function populateSelectOptions(selectId, values, placeholderText) {
  const selectEl = byId(selectId);
  if (!selectEl) return;

  const currentValue = selectEl.value;
  const normalized = [...new Set((values || []).map((v) => String(v).trim()).filter(Boolean))];

  selectEl.innerHTML = "";

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = placeholderText;
  selectEl.appendChild(placeholder);

  normalized.forEach((v) => {
    const opt = document.createElement("option");
    opt.value = v;
    opt.textContent = v;
    selectEl.appendChild(opt);
  });

  if (normalized.length > 0) {
    selectEl.value = normalized[0] === currentValue ? normalized[0] : "";
  }

  if (currentValue && normalized.includes(currentValue)) {
    selectEl.value = currentValue;
  }
}

function populateNumericSelectOptions(selectId, values, placeholderText) {
  const stringValues = (values || []).map((v) => String(v));
  populateSelectOptions(selectId, stringValues, placeholderText);
}

function formatMaybeNumber(value) {
  if (value === null || value === undefined || value === "") return "-";
  const n = Number(value);
  if (Number.isNaN(n)) return "-";
  return String(n);
}

async function fetchJson(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error("네트워크 오류가 발생했습니다. 서버 실행 상태를 확인해주세요.");
  }

  let data = {};
  try {
    data = await response.json();
  } catch {
    data = {};
  }

  if (!response.ok) {
    const msg = data.detail || data.message || `${response.status} 오류`;
    throw new Error(msg);
  }

  return data;
}

function drawBarChart(canvasId, title, rows) {
  const el = document.getElementById(canvasId);
  if (!el || !rows || rows.length === 0) return;

  if (el.chart) {
    el.chart.destroy();
  }

  el.chart = new Chart(el, {
    type: "bar",
    data: {
      labels: rows.map((r) => r.label),
      datasets: [
        {
          label: title,
          data: rows.map((r) => r.value),
          backgroundColor: "rgba(15, 92, 77, 0.68)",
          borderColor: "rgba(15, 92, 77, 1)",
          borderWidth: 1,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: {
        legend: { display: false },
        title: { display: true, text: title },
      },
      scales: { y: { beginAtZero: true } },
    },
  });
}

async function loadProfile() {
  const fallbackRegions = ["서울특별시 강남구", "서울특별시 강동구", "서울특별시 강북구", "서울특별시 강서구"];
  const fallbackRoadTypes = ["단일로 - 기타", "교차로 - 교차로안", "교차로 - 교차로부근", "기타 - 기타"];
  const fallbackWeekdays = ["월", "화", "수", "목", "금", "토", "일"];
  const fallbackMonths = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];

  try {
    const data = await fetchJson("/api/profile");

    profileSummary.textContent = jsonPretty({
      row_count: data.row_count,
      column_count: data.column_count,
      columns: data.columns,
      period: data.period,
      region_scope: data.region_scope,
      duplicate_rows: data.duplicate_rows,
      source: data.source,
      suggested_mapping: data.suggested_mapping,
    });

    const suggested = data.suggested_mapping || {};
    mapFields.forEach((k) => {
      const el = byId(`map_${k}`);
      if (el && suggested[k]) {
        el.value = suggested[k];
      }
    });

    const roadTypes = ((data.road_type_scope?.options || data.road_type_scope?.top_road_types || data.road_type_scope?.sample_road_types || []) || []).filter(Boolean);
    const regions = ((data.region_scope?.options || data.region_scope?.sample_regions || []) || []).filter(Boolean);
    const weekdays = ((data.weekday_scope?.options || data.weekday_scope?.sample_weekdays || []) || []).filter(Boolean);
    const months = ((data.time_scope?.months || data.month_scope?.options || []) || []).filter((v) => v !== null && v !== undefined && v !== "").map((v) => Number(v));

    populateSelectOptions("in_region", regions.length > 0 ? regions : fallbackRegions, "데이터에 없는 값은 표시되지 않습니다");
    populateNumericSelectOptions("in_month", months.length > 0 ? months : fallbackMonths, "데이터에 없는 값은 표시되지 않습니다");
    populateSelectOptions("in_weekday", weekdays.length > 0 ? weekdays : fallbackWeekdays, "데이터에 없는 값은 표시되지 않습니다");
    populateSelectOptions("in_road_type", roadTypes.length > 0 ? roadTypes : fallbackRoadTypes, "데이터에 없는 값은 표시되지 않습니다");

    const monthEl = byId("in_month");
    if (monthEl && !monthEl.value && months.includes(10)) monthEl.value = "10";
  } catch (err) {
    profileSummary.textContent = err.message;
    populateSelectOptions("in_region", fallbackRegions, "데이터에 없는 값은 표시되지 않습니다");
    populateNumericSelectOptions("in_month", fallbackMonths, "데이터에 없는 값은 표시되지 않습니다");
    populateSelectOptions("in_weekday", fallbackWeekdays, "데이터에 없는 값은 표시되지 않습니다");
    populateSelectOptions("in_road_type", fallbackRoadTypes, "데이터에 없는 값은 표시되지 않습니다");
  }
}

async function saveMapping() {
  const payload = {
    column_mapping: {},
    target_column: byId("target_column").value || null,
    time_column: byId("time_column").value || null,
  };

  mapFields.forEach((k) => {
    const v = byId(`map_${k}`).value;
    payload.column_mapping[k] = v || null;
  });

  setBusy("saveMappingBtn", true, "저장 중...", "매핑 저장");
  try {
    const data = await fetchJson("/api/config/mapping", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    trainSummary.textContent = jsonPretty(data);
  } catch (err) {
    trainSummary.textContent = `매핑 저장 실패: ${err.message}`;
  } finally {
    setBusy("saveMappingBtn", false, "저장 중...", "매핑 저장");
  }
}

async function trainModel() {
  trainSummary.textContent = "학습 실행 중...";
  setBusy("trainBtn", true, "학습 중...", "모델 학습 실행");
  try {
    const data = await fetchJson("/api/train", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ force: false }),
    });
    trainSummary.textContent = jsonPretty(data);
    await loadModelReport();
    await loadTrends();
  } catch (err) {
    trainSummary.textContent = `학습 실패: ${err.message}`;
  } finally {
    setBusy("trainBtn", false, "학습 중...", "모델 학습 실행");
  }
}

async function analyze() {
  const values = {
    region: byId("in_region").value,
    month: Number(byId("in_month").value),
    weekday: byId("in_weekday").value,
    hour: Number(byId("in_hour").value),
    road_type: byId("in_road_type").value,
  };

  setBusy("predictBtn", true, "분석 중...", "분석하기");
  try {
    const data = await fetchJson("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ values }),
    });

    byId("predCount").textContent = data.prediction.expected_accidents;
    byId("riskLevel").textContent = data.prediction.risk_level;

    const cmp = data.actual_comparison || {};
    byId("actualMeanCount").textContent = formatMaybeNumber(cmp.actual_mean);
    byId("predDiff").textContent = formatMaybeNumber(cmp.difference_vs_actual_mean);
    byId("actualSampleCount").textContent = formatMaybeNumber(cmp.sample_count);
    byId("actualCompareNote").textContent = cmp.message || "-";

    const c = data.dc_ai.components;
    byId("scoreDQ").textContent = c.data_quality;
    byId("scoreCov").textContent = c.training_coverage;
    byId("scoreOOD").textContent = c.ood;
    byId("scoreStab").textContent = c.stability;
    byId("scoreCal").textContent = c.calibration;
    byId("dcScore").textContent = data.dc_ai.dc_ai_score;

    const statusEl = byId("dcStatus");
    statusEl.textContent = data.dc_ai.status;
    statusEl.className = `status-pill ${statusClass(data.dc_ai.status)}`;

    byId("statusMessage").textContent = data.status_message;

    const reasonList = byId("reasonList");
    reasonList.innerHTML = "";
    (data.dc_ai.reasons || []).forEach((r) => {
      const li = document.createElement("li");
      li.textContent = r;
      reasonList.appendChild(li);
    });
  } catch (err) {
    alert(`예측 실패: ${err.message}`);
    byId("actualMeanCount").textContent = "-";
    byId("predDiff").textContent = "-";
    byId("actualSampleCount").textContent = "-";
    byId("actualCompareNote").textContent = "예측 실패로 비교 결과를 표시할 수 없습니다.";
  } finally {
    setBusy("predictBtn", false, "분석 중...", "분석하기");
  }
}

async function loadTrends() {
  try {
    const data = await fetchJson("/api/trends");
    drawBarChart("monthlyChart", "월별 사고 추이", data.monthly || []);
    drawBarChart("weekdayChart", "요일별 사고 추이", data.weekday || []);
    drawBarChart("hourlyChart", "시간대별 사고 추이", data.hourly || []);
    drawBarChart("regionChart", "지역별 사고 추이(상위 20)", data.region_top20 || []);
  } catch {
    // Visualizations are optional, so fail quietly and keep the rest of the UI usable.
  }
}

async function loadModelReport() {
  const calibEl = byId("calibrationChart");
  const compareEl = byId("modelCompareChart");
  if (!calibEl || !compareEl) return;

  let data;
  try {
    data = await fetchJson("/api/model/report");
  } catch {
    return;
  }

  if (calibEl.chart) calibEl.chart.destroy();

  const curve = data.calibration?.curve;
  if (curve) {
    calibEl.chart = new Chart(calibEl, {
      type: "line",
      data: {
        labels: curve.mean_predicted_prob,
        datasets: [
          {
            label: "Calibration",
            data: curve.fraction_of_positives,
            borderColor: "#eb6e2f",
            backgroundColor: "rgba(235, 110, 47, 0.2)",
          },
        ],
      },
      options: {
        plugins: {
          title: { display: true, text: "Calibration Curve" },
        },
      },
    });
  }

  if (compareEl.chart) compareEl.chart.destroy();

  const candidates = data.model_candidates || {};
  const labels = Object.keys(candidates);
  const rmse = labels.map((k) => candidates[k]?.rmse ?? null);

  compareEl.chart = new Chart(compareEl, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "RMSE (낮을수록 좋음)",
          data: rmse,
          backgroundColor: "rgba(22, 32, 37, 0.65)",
        },
      ],
    },
    options: {
      plugins: {
        title: { display: true, text: "모델 비교" },
      },
    },
  });
}

const startBtn = byId("startBtn");
if (startBtn) {
  startBtn.addEventListener("click", () => {
    byId("analysisPanel").scrollIntoView({ behavior: "smooth" });
  });
}

const profileBtn = byId("profileBtn");
if (profileBtn) profileBtn.addEventListener("click", loadProfile);

const saveMappingBtn = byId("saveMappingBtn");
if (saveMappingBtn) saveMappingBtn.addEventListener("click", saveMapping);

const trainBtn = byId("trainBtn");
if (trainBtn) trainBtn.addEventListener("click", trainModel);

const predictBtn = byId("predictBtn");
if (predictBtn) predictBtn.addEventListener("click", analyze);

loadProfile();
loadModelReport();
loadTrends();
