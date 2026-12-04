// หน้าแดชบอร์ดเจ้านาย (UC5–UC7) — Progressive Enhancement บน Django MVT
const PHOTO_RETENTION_DAYS = 365;

const filterForm = document.getElementById("filter-form");
const periodSelect = document.getElementById("period");
const employeeSelect = document.getElementById("employee");
const customRange = document.getElementById("custom-range");
const fromInput = document.getElementById("from");
const toInput = document.getElementById("to");

if (filterForm && periodSelect && customRange) {
  periodSelect.addEventListener("change", () => {
    const isCustom = periodSelect.value === "custom";
    customRange.hidden = !isCustom;
    if (isCustom) {
      if (fromInput) fromInput.focus();
      return;
    }
    filterForm.submit();
  });
}

if (filterForm && employeeSelect) {
  employeeSelect.addEventListener("change", () => {
    if (periodSelect && periodSelect.value === "custom" && (!fromInput?.value || !toInput?.value)) return;
    filterForm.submit();
  });
}

// เปิด-ปิดแถวรูปถ่ายประกอบ (tr.detail)
document.addEventListener("click", (e) => {
  const btn = e.target.closest(".photos-btn");
  if (!btn) return;
  const detailId = btn.getAttribute("aria-controls");
  const detail = detailId ? document.getElementById(detailId) : null;
  if (!detail) return;
  const open = detail.hidden;
  detail.hidden = !open;
  btn.setAttribute("aria-expanded", String(open));
});

// แทนที่รูปที่โหลดไม่ได้ด้วยกล่อง .missing โดยไม่ใช้ innerHTML กับข้อมูลจากระบบ
document.querySelectorAll(".shot img.photo").forEach((img) => {
  img.addEventListener("error", () => {
    const dateIso = img.dataset.date;
    const ageDays = dateIso ? (Date.now() - Date.parse(dateIso + "T00:00:00+07:00")) / 86400000 : 0;
    const why = ageDays > PHOTO_RETENTION_DAYS
      ? "รูปที่เก่ากว่า 1 ปีจะถูกลบตามนโยบาย"
      : "ไฟล์รูปหายไปจากเครื่องเซิร์ฟเวอร์";

    const box = document.createElement("div");
    box.className = "missing";
    const span = document.createElement("span");
    const strong = document.createElement("strong");
    strong.textContent = "ไม่พบรูป";
    span.append(strong, document.createElement("br"), why);
    box.appendChild(span);
    img.replaceWith(box);
  });
});
