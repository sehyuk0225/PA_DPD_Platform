# -*- coding: utf-8 -*-
"""
PAM_Power_Control v1.0  -  PAM 전원 ON / OFF + 이상 전류 감지 시 안전 OFF

PA Bench Monitor v2.5.83 (jaybaek-git/Works) 의 파워서플라이 부분 (psu_panel.py) 만 가져와 화면을 간결하게 만든 프로그램.
  · 장비: Keysight E36155A (드레인 Vdd) · Keysight N6705C (게이트 바이어스 CH1 DRV · CH2 CA · CH3 PK)
  · 동작 (바이어스 ON / OFF 순서 · 이상 감시 · 안전하게 내리기) 은 psu_panel.py 그대로 - 이 파일은 화면만 바꿈
  · 장비 없이 화면 확인: 주소에 DEMO
"""
import json
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox

import psu_panel as P

APP_NAME = "PAM_Power_Control"
APP_VER = "v1.2"

BG = "#263238"          # 맨 위 · 바이어스 칸
LCD = "#0a0f14"         # 측정값 칸
DIM = "#78909c"


def settings_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_NAME)
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return os.path.join(d, "settings.json")


def load_settings():
    try:
        with open(settings_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


class PowerControl(P.App):
    """psu_panel.App 의 동작은 그대로, 화면만 바이어스 중심으로 간결하게.
    원래 화면 (장비 앞면 · 다이얼 · SCPI 직접 보내기 등) 은 보이지 않는 칸에 만들어 두고 (동작 코드가 그 위젯을 씀),
    보이는 화면은 아래 build_compact 에서 같은 변수 (주소 · 설정 · 한계) 에 묶어 새로 만듦."""

    # ------------------------------------------------ 화면
    def build(self):
        real = self.box
        hide = ttk.Frame(real)                     # pack 안 함 → 안 보임
        self.box_left = self.box_right = self.box_extra = hide
        self.wide = False
        P.App.build(self)                          # 원래 위젯 (안 보이는 칸) + 설정 변수 self.sq · self.lim · self.var_*
        self.box_left = self.box_right = self.box_extra = real
        self.build_compact(real)

    def build_compact(self, box):
        s = self.s

        # ---- 1. 맨 위: 이름 · 상태 등 · 긴급 정지
        top = tk.Frame(box, bg=BG, bd=2, relief="ridge")
        top.pack(fill="x", padx=8, pady=(8, 4))
        r = tk.Frame(top, bg=BG)
        r.pack(fill="x", padx=8, pady=6)
        tk.Label(r, text="PAM POWER CONTROL", bg=BG, fg="white", font=("Arial", 14, "bold")).pack(side="left")
        tk.Label(r, text=APP_VER, bg=BG, fg="#90a4ae", font=("Arial", 9)).pack(side="left", padx=(4, 0))
        self.lamp = tk.Label(r, text="  OFF  ", bg="#616161", fg="white", font=("맑은 고딕", 11, "bold"), padx=6)
        self.lamp.pack(side="left", padx=12)
        tk.Button(r, text="■ 긴급 정지", bg="#c62828", fg="white", activebackground="#e53935",
                  font=("맑은 고딕", 11, "bold"), bd=3, relief="raised", command=self.seq_emergency).pack(side="right")

        # ---- 2. 연결
        cf = ttk.LabelFrame(box, text=" 파워서플라이 연결 ", padding=6)
        cf.pack(fill="x", padx=8, pady=4)
        self.lbl_visa = ttk.Label(cf, text="VISA 확인 중...", foreground="#666")
        self.lbl_visa.grid(row=0, column=0, columnspan=4, sticky="w")
        for row_, (k, name, var) in enumerate((("e", "Vdd  (E36155A)", self.var_e), ("n", "게이트  (N6705C)", self.var_n)), 1):
            ttk.Label(cf, text=name, width=15, font=("맑은 고딕", 9, "bold")).grid(row=row_, column=0, sticky="w", pady=2)
            ttk.Entry(cf, textvariable=var, width=26).grid(row=row_, column=1, sticky="we", padx=4)
            b = ttk.Button(cf, text="연결", width=9, command=lambda k=k: self.connect(k))
            b.grid(row=row_, column=2, padx=(0, 4))
            lb = tk.Label(cf, text="연결 안 됨", bg=LCD, fg="#ef5350", font=("Consolas", 8), anchor="w", padx=4)
            if k == "e":
                self.btn_e, self.lbl_e_idn = b, lb
            else:
                self.btn_n, self.lbl_n_idn = b, lb
        self.lbl_e_idn.grid(row=3, column=0, columnspan=4, sticky="we", pady=(4, 1))
        self.lbl_n_idn.grid(row=4, column=0, columnspan=4, sticky="we", pady=(0, 2))
        bf = ttk.Frame(cf)
        bf.grid(row=5, column=0, columnspan=4, sticky="we", pady=(4, 0))
        tk.Button(bf, text="⚡ 장비 모두 연결", bg="#1565c0", fg="white", activebackground="#1e88e5",
                  font=("맑은 고딕", 9, "bold"), command=self.connect_all).pack(side="left")
        tk.Button(bf, text="✕ 장비 모두 해제", bg="#5d4037", fg="white", activebackground="#795548",
                  font=("맑은 고딕", 9, "bold"), command=self.disconnect_all).pack(side="left", padx=4)
        ttk.Button(bf, text="장비 찾기 (주소 자동 입력)", command=self.scan).pack(side="left", padx=(8, 0))
        ttk.Label(bf, text="예 GPIB0::6::INSTR · 장비 없이: DEMO", foreground="#666").pack(side="left", padx=4)
        cf.columnconfigure(1, weight=1)

        # ---- 가운데: 왼쪽 = 전류 모니터링 · 이상 감시, 오른쪽 = BIAS 컨트롤 · 바이어스 설정
        body = ttk.Frame(box)
        body.pack(fill="both", expand=True, padx=0)
        colL, colR = ttk.Frame(body), ttk.Frame(body)
        colL.grid(row=0, column=0, sticky="nsew")
        colR.grid(row=0, column=1, sticky="nsew")
        body.columnconfigure(0, weight=65, uniform="col")    # 왼쪽 전류 모니터링 65 % (v1.2: BIAS 칸 30 % 줄인 만큼)
        body.columnconfigure(1, weight=35, uniform="col")    # 오른쪽 BIAS 35 %
        body.rowconfigure(0, weight=1)

        # ---- 3. 바이어스 ON / OFF (오른쪽)
        bx = tk.Frame(colR, bg=BG, bd=2, relief="ridge")
        bx.pack(fill="x", padx=8, pady=4)
        tk.Label(bx, text="BIAS", bg=BG, fg="white", font=("Arial", 12, "bold")).pack(anchor="w", padx=10, pady=(6, 0))
        r2 = tk.Frame(bx, bg=BG)
        r2.pack(fill="x", padx=8, pady=4)
        for k_, (txt, bg_, act, cmd) in enumerate((("ON", "#2e7d32", "#43a047", self.power_on),
                                                    ("OFF", "#455a64", "#607d8b", self.power_off))):
            r2.columnconfigure(k_, weight=1, uniform="pw")
            tk.Button(r2, text=txt, bg=bg_, fg="white", activebackground=act, font=("Arial", 16, "bold"), bd=3,
                      relief="raised", height=1, width=1, command=cmd).grid(row=0, column=k_, sticky="we",
                                                                             padx=(0 if k_ == 0 else 4, 0))
        self.lbl_seq = tk.Label(bx, text="대기 - ON: 게이트 ON → Vdd 0 → 목표 V (쇼트 확인) → CA → DRV 게이트로 목표 Id",
                                bg=BG, fg="#cfd8dc", font=("맑은 고딕", 10, "bold"), anchor="w", justify="left",
                                wraplength=500)
        self.lbl_seq.pack(fill="x", padx=10, pady=(0, 4))
        self.lbl_seq.bind("<Configure>", lambda e: self.lbl_seq.configure(wraplength=max(200, e.width - 10)))
        sf_ = tk.Frame(bx, bg=BG)
        sf_.pack(fill="x", padx=8, pady=(0, 8))
        self.step_lbls = []
        for k_ in range(6):
            lb = tk.Label(sf_, text="", bg="#455a64", fg="#eceff1", font=("맑은 고딕", 8), pady=2, justify="center")
            lb.pack(side="left", fill="x", expand=True, padx=1)
            self.step_lbls.append(lb)
        self.show_steps((), None)
        for k_, lb in enumerate(self.step_lbls, 1):
            lb.bind("<Button-1>", lambda e, k_=k_: self.step_click(k_))

        # ---- 4. 전류 모니터링
        mf = ttk.LabelFrame(colL, text=" 전류 모니터링 ", padding=6)
        mf.pack(fill="both", expand=True, padx=8, pady=4)
        scr = tk.Frame(mf, bg=LCD, bd=2, relief="sunken")
        scr.pack(fill="x")
        vr = tk.Frame(scr, bg=LCD)
        vr.pack(fill="x", padx=8, pady=(6, 2))
        tk.Label(vr, text=" Vdd ", bg="#ffb300", fg="black", font=("맑은 고딕", 9, "bold")).pack(side="left")
        self.m_vdd_o = tk.Label(vr, text=" OFF ", bg="#333", fg="#999", font=("Consolas", 9, "bold"))
        self.m_vdd_o.pack(side="left", padx=6)
        self.m_vdd_i = tk.Label(vr, text="---", bg=LCD, fg="#4fc3f7", font=("Consolas", 26, "bold"), anchor="e")
        self.m_vdd_i.pack(side="right")
        self.m_vdd_v = tk.Label(vr, text="---", bg=LCD, fg="#ffd54a", font=("Consolas", 16, "bold"), anchor="e")
        self.m_vdd_v.pack(side="right", padx=(0, 16))
        gt = tk.Frame(scr, bg=LCD)
        gt.pack(fill="x", padx=8, pady=(2, 8))
        self.m_g = {}
        for c in (1, 2, 3):
            col, name = P.CH_COLORS[c]
            gt.columnconfigure(c - 1, weight=1, uniform="g")
            cell = tk.Frame(gt, bg=LCD, highlightthickness=2, highlightbackground=col)
            cell.grid(row=0, column=c - 1, sticky="nsew", padx=3)
            hd = tk.Frame(cell, bg=col)
            hd.pack(fill="x")
            fg_ = "black" if c == 1 else "white"
            tk.Label(hd, text=" %d %s " % (c, name), bg=col, fg=fg_, font=("Arial", 10, "bold")).pack(side="left")
            o = tk.Label(hd, text="Off", bg=col, fg=fg_, font=("Arial", 8, "bold"))
            o.pack(side="right", padx=3)
            v = tk.Label(cell, text="---", bg=LCD, fg=col, font=("Consolas", 13, "bold"), anchor="e")
            v.pack(fill="x", padx=4, pady=(3, 0))
            i = tk.Label(cell, text="---", bg=LCD, fg="#e0e0e0", font=("Consolas", 11, "bold"), anchor="e")
            i.pack(fill="x", padx=4, pady=(0, 3))
            self.m_g[c] = {"o": o, "v": v, "i": i}
        rr = ttk.Frame(mf)                         # 읽기 간격 줄은 그래프 아래 (그래프가 남는 높이를 다 씀)
        rr.pack(side="bottom", fill="x", pady=(4, 0))
        trf = ttk.Frame(mf)
        trf.pack(fill="both", expand=True, pady=(4, 0))
        self.box_trend = trf
        self.build_trend(trf)                      # Vdd 전류 추이 (최근 60 초) · 최대 Id 선
        self.trend_cv.configure(height=360)        # v1.2: 그래프 크게 (창을 늘리면 더 커짐)
        ttk.Label(rr, text="읽기 간격").pack(side="left")
        ttk.Entry(rr, textvariable=self.var_dt, width=5, justify="right").pack(side="left", padx=2)
        ttk.Label(rr, text="초 (연결하면 자동으로 계속 읽음)").pack(side="left")
        self.lbl_rate2 = ttk.Label(rr, text="", foreground="#1f4f8f")
        self.lbl_rate2.pack(side="right")

        # ---- 5. 이상 전류 감시 (바이어스 ON 상태에서 읽을 때마다)
        ff = ttk.LabelFrame(colL, text=" 이상 전류 감시 → 감지하면 바로 안전 OFF (게이트 기본값 → Vdd 0 V) ", padding=6)
        ff.pack(fill="x", padx=8, pady=4)

        def row(par, items):
            f = ttk.Frame(par)
            f.pack(fill="x", pady=1)
            for it in items:
                if isinstance(it, tuple):
                    var, w = it
                    ttk.Entry(f, textvariable=var, width=w, justify="right").pack(side="left", padx=2)
                else:
                    ttk.Label(f, text=it).pack(side="left", padx=(2, 2))
            return f
        sq = self.sq
        row(ff, ["Vdd 최대 전류", (sq["imax"], 6), "A 넘으면 OFF"])
        row(ff, ["Vdd 급상승", (sq["spike_pct"], 5), "% 이상 그리고", (sq["spike_ma"], 6), "mA 이상 오르면 OFF"])
        row(ff, ["게이트 오차 >", (sq["gtol"], 6), "V,   게이트 전류 >", (sq["gimax"], 5), "mA 면 OFF"])
        ttk.Label(ff, text="※ 순서 경고: Vdd 가 켜져 있는데 게이트가 꺼지면 Vdd 를 바로 0 V · OFF (항상)",
                  foreground="#666").pack(anchor="w", pady=(2, 0))

        # ---- 6. 바이어스 설정 (접기 / 펼치기)
        T_OPEN, T_CLOSE = "▼ 바이어스 설정 (게이트 기본값 · 목표 전류 · Vdd · 안전 한계) - 눌러서 접기", \
                          "▶ 바이어스 설정 (게이트 기본값 · 목표 전류 · Vdd · 안전 한계) - 눌러서 펼치기"
        hdr = tk.Label(colR, text=T_CLOSE, fg="#1565c0", font=("맑은 고딕", 9, "bold"), cursor="hand2", anchor="w")
        hdr.pack(fill="x", padx=12, pady=(6, 0))
        g = ttk.Frame(colR, padding=(12, 4))

        def toggle(e=None):
            if g.winfo_ismapped():
                g.pack_forget()
                hdr.configure(text=T_CLOSE)
                self.s["pc_set_open"] = False
            else:
                g.pack(fill="x", padx=8, after=hdr)
                hdr.configure(text=T_OPEN)
                self.s["pc_set_open"] = True
        hdr.bind("<Button-1>", toggle)
        if s.get("pc_set_open", True):
            g.pack(fill="x", padx=8)
            hdr.configure(text=T_OPEN)

        def chip(f, c, t=None):
            col, name = P.CH_COLORS[c]
            tk.Label(f, text=" %s " % (t or name), bg=col, fg="black" if c == 1 else "white",
                     font=("맑은 고딕", 8, "bold")).pack(side="left", padx=(4, 1))

        def head(t, color=None):
            ttk.Label(g, text=t, font=("맑은 고딕", 9, "bold"), **({"foreground": color} if color else {})).pack(
                anchor="w", pady=(6, 0))
        head("게이트 기본값 (V)")
        f = ttk.Frame(g)
        f.pack(fill="x")
        for c in (1, 2, 3):
            chip(f, c)
            ttk.Entry(f, textvariable=sq["g%d" % c], width=7, justify="right").pack(side="left", padx=2)
        ttk.Button(f, text="게이트에 기본값만 적용", command=self.seq_apply_gate).pack(side="left", padx=8)
        head("목표 전류 (각자, 합 = Idq)")
        f = ttk.Frame(g)
        f.pack(fill="x")
        chip(f, 2, "1) CA")
        ttk.Entry(f, textvariable=sq["t_green"], width=6, justify="right").pack(side="left", padx=2)
        chip(f, 1, "2) DRV")
        ttk.Entry(f, textvariable=sq["t_yellow"], width=6, justify="right").pack(side="left", padx=2)
        ttk.Label(f, text="mA   오차 ±").pack(side="left")
        ttk.Entry(f, textvariable=sq["tol"], width=4, justify="right").pack(side="left", padx=2)
        ttk.Label(f, text="%").pack(side="left")
        self.lbl_idq = ttk.Label(f, text="", foreground="#1f4f8f")
        self.lbl_idq.pack(side="left", padx=(8, 0))
        self.show_idq()
        head("Vdd")
        row(g, ["목표", (sq["vdd"], 5), "V,  스텝", (sq["vstep"], 4), "V,  간격", (sq["vdt"], 4), "초"])
        head("게이트 조정")
        row(g, ["스텝", (sq["gstep"], 5), "V → 목표의", (sq["fine_pct"], 3), "% 부터", (sq["gfine"], 5), "V,  간격",
                (sq["gdt"], 4), "초"])
        row(g, ["도달 후", (sq["settle"], 4), "초 동안 미세 조정 (±", (sq["settle_band"], 4), "mA 안이면 그대로)"])
        row(g, ["Vdd 목표에서 Id ≥", (sq["biased"], 5), "mA 면 '바이어스 걸린 상태' 로 봄"])
        head("OFF 순서")
        row(g, ["CA · DRV 게이트를", (sq["off_g"], 6), "V 까지 올림 → 0 V 에서", (sq["off_w1"], 4), "초 → Vdd OFF →",
                (sq["off_w2"], 4), "초 → 게이트 OFF"])
        head("ON 순서 중 이상 판정", "#c62828")
        row(g, ["게이트 내리기 전 Vdd ≥", (sq["short"], 5), "mA (쇼트) · Vdd 올리는 동안 전류 제한", (sq["ramp_ilim"], 4),
                "mA (0 = 안 씀)"])
        row(g, ["게이트 조정 중 전류가 목표 ×", (sq["over"], 4), "넘으면 이상"])
        head("안전 한계 (이 범위 밖으로는 설정 안 함)", "#c62828")
        lim = self.lim
        row(g, ["Vdd 최대", (lim["vdd_max"], 5), "V,  전류 제한", (lim["vdd_imax"], 5), "A"])
        row(g, ["게이트", (lim["g_min"], 5), "~", (lim["g_max"], 5), "V,  전류 제한", (lim["g_imax"], 5), "A"])

        # ---- 7. 기록
        lf = ttk.LabelFrame(box, text=" 기록 ", padding=4)
        lf.pack(fill="both", expand=True, padx=8, pady=(6, 8))
        self.log = tk.Text(lf, height=7, font=("Consolas", 9))
        self.log.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(lf, command=self.log.yview)
        sb.pack(side="right", fill="y")
        self.log.configure(yscrollcommand=sb.set)
        self.log.tag_configure("err", foreground="#c62828")
        self.log.tag_configure("ok", foreground="#2e7d32")

    def disconnect_all(self):
        """연결된 장비 모두 해제 (바이어스가 켜져 있거나 순서 중이면 한 번 더 확인 - 해제하면 감시도 멈춤)"""
        conn = [k for k in ("e", "n") if self.inst[k] is not None]
        if not conn:
            P.App.handle(self, ("log", "연결된 장비가 없습니다."))
            return
        if self.seq_running:
            messagebox.showwarning(P.APP, "전원 순서가 진행 중입니다. 끝난 뒤 해제하세요 (멈추려면 [■ 긴급 정지]).")
            return
        if not self.all_off() and not messagebox.askyesno(
                P.APP, "PAM 전원이 켜져 있습니다 (바이어스 ON).\n\n전원은 그대로 두고 연결만 해제할까요?\n"
                       "(해제하면 이상 전류 감시가 멈춥니다)"):
            return
        if self.polling:
            self.toggle_poll()
        for k in conn:
            self.connect(k)                       # 연결된 장비에 connect = 연결 해제
        P.App.handle(self, ("log", "장비 모두 해제", "ok"))

    # ------------------------------------------------ 받은 값 → 보이는 화면
    def handle(self, m):
        kind = m[0]
        if kind == "found":                       # 장비 찾기: IDN 으로 주소 칸 자동 입력
            P.App.handle(self, m)
            got = []
            for r, idn in m[1]:
                u = (idn or "").upper()
                if r.upper().startswith("DEMO"):
                    continue
                if "E361" in u:
                    self.var_e.set(r)
                    got.append("E36155A = " + r)
                elif "N67" in u:
                    self.var_n.set(r)
                    got.append("N6705C = " + r)
            P.App.handle(self, ("log", "주소 자동 입력: " + (", ".join(got) if got else "찾은 장비 없음 (DEMO 로 시험 가능)"),
                                "ok" if got else "err"))
            return
        P.App.handle(self, m)
        try:
            if kind == "conn" and m[2] and not self.polling:
                self.toggle_poll()               # 연결하면 바로 계속 읽기 (감시는 읽을 때만 동작)
            elif kind == "conn" and not m[2]:    # 해제: 그 장비 값 지움
                if m[1] == "e":
                    self.m_vdd_v.configure(text="---")
                    self.m_vdd_i.configure(text="---")
                    self.m_vdd_o.configure(text=" OFF ", bg="#333", fg="#999")
                else:
                    for w in self.m_g.values():
                        w["v"].configure(text="---")
                        w["i"].configure(text="---")
                        w["o"].configure(text="Off")
            elif kind == "tick":
                self.lbl_rate2.configure(text=self.lbl_rate.cget("text"))
            elif kind == "e":
                v = m[1]
                self.m_vdd_v.configure(text="%.3f V" % v["vm"] if v["vm"] == v["vm"] else "---")
                self.m_vdd_i.configure(text=self.fmt_a(v["im"]))
                if "o" in v:
                    on = v["o"] in ("1", "ON")
                    self.m_vdd_o.configure(text=" ON " if on else " OFF ", bg="#2e7d32" if on else "#333",
                                           fg="white" if on else "#999")
            elif kind == "n":
                for c, v in m[1].items():
                    if c not in self.m_g:
                        continue
                    w = self.m_g[c]
                    w["v"].configure(text="%+.3f V" % v["vm"])
                    w["i"].configure(text=self.fmt_a(v["im"]))
                    if "o" in v:
                        w["o"].configure(text="On" if v["o"] in ("1", "ON") else "Off")
        except tk.TclError:
            pass

    # ------------------------------------------------ 끝낼 때: 설정 저장 · 켜져 있으면 확인
    def save_settings(self):
        try:
            d = dict(self.s)
            d.update(self.get_settings())
            d["psu_dt"] = self.var_dt.get()
            with open(settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
        except Exception as e:
            try:
                P.App.handle(self, ("log", "설정 저장 실패: %s" % e, "err"))
            except Exception:
                pass

    def on_close(self):
        if self.seq_running:
            if not messagebox.askyesno(P.APP, "전원 순서가 진행 중입니다.\n그래도 끝낼까요? (진행 중인 순서는 멈춤)"):
                return
            self.seq_abort = True
        elif not self.all_off() and (self.inst["e"] is not None or self.inst["n"] is not None):
            if not messagebox.askyesno(P.APP, "PAM 전원이 켜져 있습니다 (바이어스 ON).\n\n"
                                              "끄지 않고 프로그램만 끝낼까요?\n(끝내면 이상 전류 감시도 멈춥니다)"):
                return
        self.save_settings()
        P.App.on_close(self)


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    P.APP = "PAM Power Control"                    # 확인 창 제목
    root = tk.Tk()
    s = load_settings()
    app = PowerControl(root, settings=s)
    root.title("%s %s - PAM 전원 ON / OFF · 이상 전류 감시 (E36155A / N6705C)" % (APP_NAME, APP_VER))
    root.geometry("1280x940")
    try:
        ico = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "pam_power.ico")
        if os.path.exists(ico):
            root.iconbitmap(ico)
    except Exception:
        pass
    root.mainloop()


if __name__ == "__main__":
    main()
