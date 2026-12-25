const els = {
  tag: document.getElementById("alarmTag"),
  orb: document.getElementById("alarmOrb"),
  title: document.getElementById("alarmTitle"),
  detail: document.getElementById("alarmDetail"),
  lamp: document.getElementById("lampDevice"),
  buzzer: document.getElementById("buzzerDevice"),
  lampText: document.getElementById("lampText"),
  buzzerText: document.getElementById("buzzerText"),
  button: document.getElementById("playButton"),
  btnLabel: document.getElementById("btnLabel"),
  frame: document.getElementById("videoFrame"),
  steps: [...document.querySelectorAll(".steps li")],
};

const stages = [
  { title: "检测到违规行为", detail: "YOLOv8n 在画面中识别到未佩戴安全帽目标", tag: "检测到违规", alarm: true, done: 1, lamp: "报警中", buzzer: "报警中", lampOn: true, buzzerOn: true, frame: true },
  { title: "声光报警已触发", detail: "红灯点亮 · 蜂鸣器启动，完成后写 0 复位", tag: "声光报警", alarm: true, done: 1, lamp: "红灯点亮", buzzer: "蜂鸣器启动", lampOn: true, buzzerOn: true, frame: true },
  { title: "正在播报安全提醒", detail: "“警告：检测到未佩戴安全帽，请立即佩戴”", tag: "语音提醒", alarm: true, done: 2, lamp: "红灯点亮", buzzer: "蜂鸣器启动", lampOn: true, buzzerOn: true, frame: true },
  { title: "违规证据已留存", detail: "带检测框的截图已上传 MinIO，返回截图链接", tag: "证据留存", alarm: true, done: 3, lamp: "红灯点亮", buzzer: "蜂鸣器启动", lampOn: true, buzzerOn: true, frame: true },
  { title: "告警链路已完成", detail: "原始记录：1 人未佩戴 · 声光、语音与截图均成功，设备已复位", tag: "回放完成", alarm: false, done: 4, lamp: "已复位", buzzer: "已复位", lampOn: false, buzzerOn: false, frame: false },
];

let timers = [];
function clearTimers() {
  timers.forEach((id) => window.clearTimeout(id));
  timers = [];
}

function render(stage) {
  els.title.textContent = stage.title;
  els.detail.textContent = stage.detail;
  els.tag.textContent = stage.tag;
  els.lampText.textContent = stage.lamp;
  els.buzzerText.textContent = stage.buzzer;
  els.lamp.classList.toggle("on", stage.lampOn);
  els.buzzer.classList.toggle("on", stage.buzzerOn);
  els.orb.classList.toggle("danger", stage.alarm);
  els.orb.classList.toggle("complete", !stage.alarm);
  els.frame.classList.toggle("alarm-frame", stage.frame);
  els.steps.forEach((li, idx) => {
    li.classList.toggle("done", idx < stage.done);
    li.classList.toggle("current", idx === stage.done - 1 && stage.done < 4);
  });
}

function play() {
  clearTimers();
  els.button.disabled = true;
  els.btnLabel.textContent = "正在回放…";
  // Reset visual state before the replay.
  els.title.textContent = "正在分析画面…";
  els.detail.textContent = "模型推理 · 规则判定";
  els.tag.textContent = "检测中";
  els.orb.classList.remove("danger", "complete");
  els.lamp.classList.remove("on");
  els.buzzer.classList.remove("on");
  els.lampText.textContent = "待机";
  els.buzzerText.textContent = "待机";
  els.frame.classList.remove("alarm-frame");
  els.steps.forEach((li) => li.classList.remove("done", "current"));

  const delays = [700, 1900, 3400, 4900];
  stages.slice(0, 4).forEach((stage, index) => {
    timers.push(window.setTimeout(() => render(stage), delays[index]));
  });
  timers.push(window.setTimeout(() => {
    render(stages[4]);
    els.button.disabled = false;
    els.btnLabel.textContent = "重新播放告警链路";
  }, 6600));
}

els.button.addEventListener("click", play);
render(stages[4]);
window.setTimeout(play, 450);
