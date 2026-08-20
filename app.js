// Drives the filter panel + table for index.html.
// Expects `jobData` (from data.js) to already be defined on the page.

const RANGE_FIELDS = ["ctc", "cgpa", "gross", "fixedTakeHome", "baseSalary", "firstYearCtc"];

const SELECT_FIELDS = [
    { id: "bondsSelect", field: "bonds" },
    { id: "backlogSelect", field: "backlog" },
    { id: "pwdSelect", field: "pwd" },
    { id: "shortlistSelect", field: "shortlist" },
    { id: "writtenTestSelect", field: "writtenTest" },
    { id: "writtenTestModeSelect", field: "writtenTestMode" },
];

const state = {
    ranges: {},   // field -> { min, max, hideMissing }
    selects: {},  // field -> value
    deadlineFrom: "",
    deadlineTo: "",
    query: "",
};

const rows = [];

function fastMatch(query, text) {
    let qi = 0;
    let gap = 0;

    for (let ti = 0; ti < text.length; ti++) {
        if (text[ti] === query[qi]) {
            qi++;
            gap = 0;
        } else {
            gap++;
        }

        if (gap > 3) {
            return false;
        }

        if (qi === query.length) {
            return true;
        }
    }

    return false;
}

function matchesQuery(query, r) {
    if (!query) return true;

    if (r.text.includes(query)) return true;

    const compactQuery = query.replace(/\s+/g, "");
    if (compactQuery.length >= 2 && fastMatch(compactQuery, r.compact)) {
        return true;
    }

    return false;
}

function fieldBounds(field) {
    let min = Infinity;
    let max = -Infinity;
    for (const job of jobData) {
        const v = job[field];
        if (v === null || v === undefined) continue;
        if (v < min) min = v;
        if (v > max) max = v;
    }
    if (min === Infinity) {
        min = 0;
        max = 0;
    }
    return { min, max };
}

function niceStep(field) {
    if (field === "ctc") return 0.5;
    if (field === "cgpa") return 0.1;
    return 10000;
}

function setupRangeFilter(container) {
    const field = container.dataset.field;
    const { min, max } = fieldBounds(field);
    const step = niceStep(field);

    const minSlider = container.querySelector(".range-slider-min");
    const maxSlider = container.querySelector(".range-slider-max");
    const minNumber = container.querySelector(".range-number-min");
    const maxNumber = container.querySelector(".range-number-max");
    const track = container.querySelector(".track-fill");
    const missingCheckbox = container.querySelector(".missing-checkbox");

    for (const el of [minSlider, maxSlider, minNumber, maxNumber]) {
        el.min = min;
        el.max = max;
        el.step = step;
    }
    minSlider.value = min;
    maxSlider.value = max;
    minNumber.value = min;
    maxNumber.value = max;

    state.ranges[field] = { min, max, boundsMin: min, boundsMax: max, hideMissing: false };

    function updateTrack() {
        const lo = Number(minSlider.value);
        const hi = Number(maxSlider.value);
        const span = max - min || 1;
        const left = ((lo - min) / span) * 100;
        const right = ((hi - min) / span) * 100;
        track.style.left = left + "%";
        track.style.right = (100 - right) + "%";
    }

    function commit() {
        let lo = Number(minSlider.value);
        let hi = Number(maxSlider.value);
        if (lo > hi) {
            [lo, hi] = [hi, lo];
        }
        state.ranges[field].min = lo;
        state.ranges[field].max = hi;
        minNumber.value = lo;
        maxNumber.value = hi;
        minSlider.value = lo;
        maxSlider.value = hi;
        updateTrack();
        applyFilters();
    }

    minSlider.addEventListener("input", commit);
    maxSlider.addEventListener("input", commit);

    minNumber.addEventListener("change", () => {
        minSlider.value = clampNum(minNumber.value, min, max);
        commit();
    });
    maxNumber.addEventListener("change", () => {
        maxSlider.value = clampNum(maxNumber.value, min, max);
        commit();
    });

    missingCheckbox.addEventListener("change", () => {
        state.ranges[field].hideMissing = missingCheckbox.checked;
        applyFilters();
    });

    updateTrack();
}

function clampNum(v, min, max) {
    v = Number(v);
    if (isNaN(v)) return min;
    return Math.min(max, Math.max(min, v));
}

function setupSelectFilter(id, field) {
    const el = document.getElementById(id);
    state.selects[field] = "";
    el.addEventListener("change", () => {
        state.selects[field] = el.value;
        applyFilters();
    });
}

function buildRows() {
    const tbody = document.getElementById("noticeTableBody");
    const frag = document.createDocumentFragment();

    for (const job of jobData) {
        const tr = document.createElement("tr");

        const companyTd = document.createElement("td");
        companyTd.className = "company-cell";
        companyTd.textContent = job.company;
        tr.appendChild(companyTd);

        const roleTd = document.createElement("td");
        roleTd.className = "role-cell";
        roleTd.title = job.role;
        roleTd.textContent = job.role;
        tr.appendChild(roleTd);

        const ctcTd = document.createElement("td");
        ctcTd.textContent = job.ctcRaw || "—";
        tr.appendChild(ctcTd);

        const cgpaTd = document.createElement("td");
        cgpaTd.textContent = cgpaLabel(job);
        tr.appendChild(cgpaTd);

        const cvOpenTd = document.createElement("td");
        cvOpenTd.className = "date-cell";
        cvOpenTd.appendChild(dateCellContent(job.cvOpenDate, job.cvOpenTime));
        tr.appendChild(cvOpenTd);

        const deadlineTd = document.createElement("td");
        deadlineTd.className = "date-cell";
        deadlineTd.appendChild(dateCellContent(job.deadlineDate, job.deadlineTime));
        tr.appendChild(deadlineTd);

        const openTd = document.createElement("td");
        const a = document.createElement("a");
        a.className = "open-btn";
        a.href = job.href;
        a.target = "_blank";
        a.textContent = "Open";
        openTd.appendChild(a);
        tr.appendChild(openTd);

        frag.appendChild(tr);

        const text = tr.innerText ? tr.innerText.toLowerCase() : buildSearchText(job);
        rows.push({
            el: tr,
            job,
            text,
            compact: text.replace(/\s+/g, ""),
        });
    }

    tbody.appendChild(frag);
}

function buildSearchText(job) {
    return [job.company, job.role, job.ctcRaw].join(" ").toLowerCase();
}

function cgpaLabel(job) {
    if (job.cgpaCriteria === "No") return "No criteria";
    if (job.cgpa === null || job.cgpa === undefined) return "Unspecified";
    return job.cgpa.toFixed(1).replace(/\.0$/, "");
}

function dateCellContent(date, time) {
    const wrap = document.createDocumentFragment();
    const top = document.createElement("div");
    top.className = "date-top";
    top.textContent = date || "—";
    const bottom = document.createElement("div");
    bottom.className = "date-bottom";
    bottom.textContent = time || "";
    wrap.appendChild(top);
    wrap.appendChild(bottom);
    return wrap;
}

function passesRange(job, field) {
    const r = state.ranges[field];
    const v = job[field];

    if (v === null || v === undefined) {
        return !r.hideMissing;
    }

    return v >= r.min && v <= r.max;
}

function passesSelect(job, field) {
    const wanted = state.selects[field];
    if (!wanted) return true;
    return job[field] === wanted;
}

function passesDeadline(job) {
    if (state.deadlineFrom && (!job.deadlineDate || job.deadlineDate < state.deadlineFrom)) {
        return false;
    }
    if (state.deadlineTo && (!job.deadlineDate || job.deadlineDate > state.deadlineTo)) {
        return false;
    }
    return true;
}

let pendingFrame = null;

function applyFilters() {
    if (pendingFrame) return;
    pendingFrame = requestAnimationFrame(() => {
        pendingFrame = null;
        runFilters();
    });
}

function runFilters() {
    const query = state.query.toLowerCase().trim();
    let visible = 0;

    for (const r of rows) {
        let ok = matchesQuery(query, r);

        if (ok) {
            for (const field of RANGE_FIELDS) {
                if (!passesRange(r.job, field)) {
                    ok = false;
                    break;
                }
            }
        }

        if (ok) {
            for (const { field } of SELECT_FIELDS) {
                if (!passesSelect(r.job, field)) {
                    ok = false;
                    break;
                }
            }
        }

        if (ok && !passesDeadline(r.job)) {
            ok = false;
        }

        r.el.style.display = ok ? "" : "none";
        if (ok) visible++;
    }

    document.getElementById("resultCount").textContent =
        `Showing ${visible} of ${rows.length}`;
}

function resetAll() {
    document.getElementById("q").value = "";
    state.query = "";

    document.querySelectorAll(".range-filter").forEach(setupRangeFilter);
    document.querySelectorAll(".missing-checkbox").forEach(cb => (cb.checked = false));

    for (const { id, field } of SELECT_FIELDS) {
        document.getElementById(id).value = "";
        state.selects[field] = "";
    }

    document.getElementById("deadlineFrom").value = "";
    document.getElementById("deadlineTo").value = "";
    state.deadlineFrom = "";
    state.deadlineTo = "";

    applyFilters();
}

window.addEventListener("DOMContentLoaded", () => {
    buildRows();

    document.querySelectorAll(".range-filter").forEach(setupRangeFilter);

    for (const { id, field } of SELECT_FIELDS) {
        setupSelectFilter(id, field);
    }

    document.getElementById("q").addEventListener("keyup", (e) => {
        state.query = e.target.value;
        applyFilters();
    });

    document.getElementById("deadlineFrom").addEventListener("change", (e) => {
        state.deadlineFrom = e.target.value;
        applyFilters();
    });
    document.getElementById("deadlineTo").addEventListener("change", (e) => {
        state.deadlineTo = e.target.value;
        applyFilters();
    });

    document.getElementById("resetBtn").addEventListener("click", resetAll);

    applyFilters();
});
