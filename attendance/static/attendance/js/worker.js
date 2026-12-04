// หน้าพนักงาน (UC1–UC4) — Progressive Enhancement บน Django MVT
const $ = (id) => document.getElementById(id);

const FULL_DAY_MINUTES = 480;
const STALE_RUNNING_MINUTES = 720;  // เข้างานค้างเกิน 12 ชม. = น่าจะลืมกดออกงาน
const TICK_MS = 10_000;             // นับสดทุก 10 วินาที
const THAI_OFFSET_MS = 7 * 3600 * 1000;
const PHOTO_MAX_SIDE = 1280;        // ด้านยาวสุดของรูปที่ส่ง — ยังเห็นหน้าคนชัด
const PHOTO_QUALITY = 0.8;
const NETWORK_ERROR = "เชื่อมต่อระบบไม่ได้ ตรวจสอบว่าต่อ Wi-Fi ของออฟฟิศอยู่ แล้วลองอีกครั้ง";
const LABEL = { in: "เข้างาน", out: "ออกงาน" };

// เซิร์ฟเวอร์ส่ง ISO ที่มี +07:00 เสมอ จึงตัด HH:MM ได้ตรงๆ ไม่ต้องแปลงเขตเวลา
const hhmm = (iso) => (iso ? iso.slice(11, 16) : "");
const hoursText = (m) => `${Math.floor(m / 60)} ชม. ${m % 60} นาที`;

// ชั่วโมงสดของวันนี้ = ที่ออกงานแล้ว + รอบที่ยังไม่ออกนับถึงตอนนี้
// ไม่เชื่อนาฬิกามือถือ (BR2): เก็บส่วนต่างระหว่าง server_now กับ Date.now() แล้วนับต่อจากนั้น
class LiveHours {
  constructor(data) {
    this.completed = Number(data.worked_minutes) || 0;
    this.openSince = data.open_since ? Date.parse(data.open_since) : null;
    this.offset = data.server_now ? Date.parse(data.server_now) - Date.now() : 0;
    this.serverDay = data.server_now
      ? data.server_now.slice(0, 10)
      : new Date(Date.now() + THAI_OFFSET_MS).toISOString().slice(0, 10);
  }

  get running() {
    return this.openSince !== null;
  }

  now() {
    return Date.now() + this.offset;
  }

  minutes() {
    if (!this.running) return this.completed;
    return this.completed + Math.max(0, Math.floor((this.now() - this.openSince) / 60000));
  }

  // ข้ามเที่ยงคืนเวลาไทย: รอบที่ค้างไม่ถูกยกไปวันใหม่ (BR3 นับเฉพาะวันนี้) ต้องถามเซิร์ฟเวอร์ใหม่
  dayChanged() {
    return new Date(this.now() + THAI_OFFSET_MS).toISOString().slice(0, 10) !== this.serverDay;
  }
}

// ย่อรูปจากกล้องมือถือ (2–6 MB) เหลือราว 200 KB ก่อนอัปโหลด และวาดใหม่ลง canvas เพื่อตัด EXIF/พิกัดออก
// ถ้าย่อไม่ได้ (เช่น เบราว์เซอร์เปิด HEIC ไม่ได้) ส่งไฟล์เดิมเพื่อไม่ให้บันทึกไม่ได้
async function shrinkPhoto(file) {
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, PHOTO_MAX_SIDE / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", PHOTO_QUALITY));
    if (!blob) return file;
    return new File([blob], "photo.jpg", { type: "image/jpeg" });
  } catch {
    return file;
  }
}

function getCsrfToken(form) {
  const input = form ? form.querySelector('input[name="csrfmiddlewaretoken"]') : null;
  if (input && input.value) return input.value;
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

class WorkerPage {
  constructor() {
    this.statusEl = $("status");
    this.formEl = $("clock-form");
    this.noticeEl = $("notice");
    this.todayUrl = this.statusEl.dataset.todayUrl;
    this.clockUrl = this.statusEl.dataset.clockUrl || this.formEl.action;
    this.nextType = this.statusEl.dataset.nextAction || null;
    this.photo = null;
    this.upload = null;
    this.previewUrl = null;
    this.live = null;
    this.openSinceText = null;
    this.timer = null;
    this.lastPainted = null;
  }

  init() {
    this.bindEvents();
    this.renderHours({
      worked_minutes: Number(this.statusEl.dataset.workedMinutes) || 0,
      open_since: this.statusEl.dataset.openSince || null,
      server_now: this.statusEl.dataset.serverNow || "",
    });
    this.showStep("start");
  }

  showNotice(msg) {
    this.noticeEl.textContent = msg;
  }

  clearNotice() {
    this.noticeEl.textContent = "";
  }

  bindEvents() {
    $("clock-btn").addEventListener("click", () => this.onClockClick());
    $("photo").addEventListener("change", (e) => this.onPhotoChange(e));
    $("cancel-btn").addEventListener("click", () => this.onCancel());
    this.formEl.addEventListener("submit", (e) => this.onConfirm(e));
    $("done-btn").addEventListener("click", () => this.onDone());
    // มือถือพักหน้าจอ/สลับแอปแล้ว timer หยุด — กลับมาเห็นหน้าเมื่อไหร่ถามเซิร์ฟเวอร์ใหม่
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) this.refreshStatus().catch(() => {});
    });
  }

  // ---------- UC4: ชั่วโมงสะสมวันนี้ ----------

  renderHours(data) {
    this.live = new LiveHours(data);
    this.openSinceText = data.open_since ? hhmm(data.open_since) : null;
    this.lastPainted = null;
    this.paint();
    this.startTicking();
  }

  paint() {
    const live = this.live;
    const m = live.minutes();
    const key = `${m}|${live.running}`;
    if (key === this.lastPainted) return;
    this.lastPainted = key;

    const running = live.running;
    $("hours").innerHTML = `${Math.floor(m / 60)}<small>ชม.</small>${m % 60}<small>นาที</small>`;

    const note = $("hours-note");
    note.classList.toggle("is-warn", running && m >= STALE_RUNNING_MINUTES);
    if (!running) {
      note.textContent = m >= FULL_DAY_MINUTES ? "ครบ 8 ชั่วโมงแล้ว" : "";
    } else if (m >= STALE_RUNNING_MINUTES) {
      note.textContent = `เข้างานเมื่อ ${this.openSinceText} น. มานานผิดปกติ ลืมบันทึกออกงานหรือเปล่า`;
    } else if (m >= FULL_DAY_MINUTES) {
      note.textContent = "ครบ 8 ชั่วโมงแล้ว (ยังนับอยู่ จนกว่าจะบันทึกออกงาน)";
    } else {
      note.textContent = `เข้างานเมื่อ ${this.openSinceText} น.`;
    }

    const filled = Math.min(8, Math.floor(m / 60));
    const solid = Math.min(filled, Math.floor(live.completed / 60));
    const cells = [];
    for (let i = 0; i < 8; i++) {
      const cls = i >= filled ? "" : i < solid ? " is-filled" : " is-filled is-live";
      cells.push(`<span class="tape-cell${cls}"><i></i></span>`);
    }
    const tape = $("tape");
    tape.innerHTML = cells.join("");
    tape.classList.toggle("is-full", m >= FULL_DAY_MINUTES);
    tape.setAttribute("aria-label", `ทำงานแล้ว ${hoursText(m)}${running ? " (กำลังนับ)" : ""} จากเกณฑ์ 8 ชั่วโมง`);
  }

  startTicking() {
    this.stopTicking();
    if (this.live && this.live.running) this.timer = setInterval(() => this.tick(), TICK_MS);
  }

  stopTicking() {
    if (this.timer !== null) clearInterval(this.timer);
    this.timer = null;
  }

  tick() {
    if (this.live.dayChanged()) {
      this.refreshStatus().catch(() => {});
      return;
    }
    this.paint();
  }

  renderLog(events) {
    const list = $("log");
    list.replaceChildren();
    if (!events || events.length === 0) {
      const li = document.createElement("li");
      li.className = "muted";
      li.textContent = "วันนี้ยังไม่มีการบันทึกเวลา";
      list.appendChild(li);
      return;
    }
    for (const ev of events) {
      const li = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = LABEL[ev.type] || ev.type;
      const time = document.createElement("span");
      time.className = "t";
      time.textContent = ev.time_label || (hhmm(ev.recorded_at) + " น.");
      li.append(label, time);
      list.appendChild(li);
    }
  }

  async requestJson(url, options = {}) {
    let res;
    let body;
    try {
      res = await fetch(url, {
        credentials: "same-origin",
        ...options,
        headers: { Accept: "application/json", ...(options.headers || {}) },
      });
      body = await res.json();
    } catch {
      throw new Error(NETWORK_ERROR);
    }
    if (res.status === 401 || body.error === "UNAUTHENTICATED") {
      location.assign("/login/");
      throw new Error("กรุณาเข้าสู่ระบบใหม่");
    }
    if (!res.ok || body.ok === false) {
      const err = new Error(body.message || body.error || NETWORK_ERROR);
      err.code = body.error;
      throw err;
    }
    return body;
  }

  async refreshStatus() {
    const data = await this.requestJson(this.todayUrl);
    this.renderHours(data);
    this.renderLog(data.events);
    if ("next_action" in data) {
      this.nextType = data.next_action || null;
    } else {
      this.nextType = data.last_type === "out" ? null : data.last_type === "in" ? "out" : "in";
    }
    $("clock-type").value = this.nextType || "";
    if (this.nextType) $("clock-btn").textContent = "บันทึก" + LABEL[this.nextType];
  }

  // ---------- UC2 / UC3: ถ่ายรูปและบันทึก ----------

  clearPhoto() {
    if (this.previewUrl) URL.revokeObjectURL(this.previewUrl);
    this.photo = null;
    this.upload = null;
    this.previewUrl = null;
    $("photo").value = "";
    $("preview").hidden = true;
    $("preview").removeAttribute("src");
    $("camera-label").textContent = "ถ่ายรูป";
    $("confirm-btn").disabled = true;
  }

  showStep(step) {
    // ขั้นถ่ายรูปซ่อนสรุปชั่วโมงไว้ชั่วคราว ให้จอมือถือเห็นแค่สิ่งที่ต้องทำ
    this.statusEl.hidden = step === "photo";
    $("clock-btn").hidden = step !== "start" || !this.nextType;
    $("day-complete").hidden = step !== "start" || Boolean(this.nextType);
    this.formEl.hidden = step !== "photo";
    $("done").hidden = step !== "done";
    if (step !== "photo") this.clearPhoto();
  }

  onClockClick() {
    if (!this.nextType) return;
    this.clearNotice();
    const label = LABEL[this.nextType];
    $("clock-type").value = this.nextType;
    $("photo-hint").textContent = `ถ่ายรูปตนเองเพื่อยืนยันการ${label}`;
    $("confirm-btn").textContent = "บันทึก" + label;
    this.showStep("photo");
    $("photo").focus();
  }

  // BR1: ต้องมีรูปก่อนจึงกดบันทึกได้
  onPhotoChange(e) {
    const file = e.target.files[0];
    if (!file) return;
    if (this.previewUrl) URL.revokeObjectURL(this.previewUrl);
    this.photo = file;
    this.upload = null;
    this.previewUrl = URL.createObjectURL(file);
    $("preview").src = this.previewUrl;
    $("preview").hidden = false;
    $("camera-label").textContent = "ถ่ายใหม่";
    $("confirm-btn").disabled = false;
  }

  onCancel() {
    this.showStep("start");
    $("clock-btn").focus();
  }

  async onConfirm(e) {
    e.preventDefault();
    if (!this.photo || !this.nextType) return;
    $("confirm-btn").disabled = true;
    this.clearNotice();
    try {
      const formData = new FormData();
      formData.append("type", this.nextType);
      this.upload ??= await shrinkPhoto(this.photo);
      formData.append("photo", this.upload);
      const result = await this.requestJson(this.clockUrl, {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken(this.formEl) },
        body: formData,
      });
      const message = `บันทึก${LABEL[result.type] || result.type}แล้ว`;
      const time = result.time_label || (hhmm(result.recorded_at) + " น.");
      $("done-label").textContent = message;
      $("done-time").textContent = time;
      $("announce").textContent = `${message} เวลา ${time}`;
      await this.refreshStatus().catch(() => {});
      this.showStep("done");
      $("done-btn").focus();
    } catch (err) {
      this.showNotice(err.message);
      $("confirm-btn").disabled = false;
    }
  }

  onDone() {
    $("announce").textContent = "";
    this.showStep("start");
    if (this.nextType) $("clock-btn").focus();
  }
}

if ($("status") && $("clock-form")) {
  new WorkerPage().init();
}
