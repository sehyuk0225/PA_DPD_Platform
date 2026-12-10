# -*- coding: utf-8 -*-
"""
PAM_Power_Control v1.0  -  PAM 전원 ON / OFF + 이상 전류 감지 시 안전 OFF

PA Bench Monitor v2.5.83 (jaybaek-git/Works) 의 파워서플라이 부분 (psu_panel.py) 만 가져와 화면을 간결하게 만든 프로그램.
  · 장비 5 대 (v1.4 · PA Bench Monitor Site2 와 같은 구성 · site2.py):
      Vdd   = E3632A (1) + E3632A (2) 직렬 (예 24 V + 24.5 V = 48.5 V · 앞 장비 먼저 올리고 뒤 장비)
      게이트 = DRV: E3631A (1) +6V · CA: N6705C CH1 · PK: E3631A (2) +6V (또는 +25V)
      프로그램 안에서는 Vdd 1 대 · 게이트 1 대 (CH1 DRV · CH2 CA · CH3 PK) 로 보임
  · 동작 (바이어스 ON / OFF 순서 · 이상 감시 · 안전하게 내리기) 은 psu_panel.py 그대로 - 이 파일은 화면만 바꿈
  · 장비 없이 화면 확인: 주소에 DEMO
"""
import json
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import time

import psu_panel as P
import site2                                       # PA Bench Monitor Site2: E3632A × 2 (Vdd 직렬) · E3631A × 2 + N6705C (게이트)
site2.install()                                    # psu_panel 의 장비 열기만 감쌈 (바이어스 순서 · 감시는 그대로)

APP_NAME = "PAM_Power_Control"
APP_VER = "v1.5"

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
        s, sq, lim = self.s, self.sq, self.lim

        # ---- 맨 위 (모든 탭 공통): 이름 · 상태 등 · 연결 상태 · 모두 연결 / 해제 · 긴급 정지
        top = tk.Frame(box, bg=BG, bd=2, relief="ridge")
        top.pack(side="top", fill="x", padx=8, pady=(8, 4))
        r = tk.Frame(top, bg=BG)
        r.pack(fill="x", padx=8, pady=6)
        tk.Label(r, text="PAM POWER CONTROL", bg=BG, fg="white", font=("Arial", 14, "bold")).pack(side="left")
        tk.Label(r, text=APP_VER, bg=BG, fg="#90a4ae", font=("Arial", 9)).pack(side="left", padx=(4, 0))
        self.lamp = tk.Label(r, text="  OFF  ", bg="#616161", fg="white", font=("맑은 고딕", 11, "bold"), padx=6)
        self.lamp.pack(side="left", padx=12)
        tk.Button(r, text="■ 긴급 정지", bg="#c62828", fg="white", activebackground="#e53935",
                  font=("맑은 고딕", 11, "bold"), bd=3, relief="raised", command=self.seq_emergency).pack(side="right")
        tk.Button(r, text="✕ 장비 모두 해제", bg="#5d4037", fg="white", activebackground="#795548",
                  font=("맑은 고딕", 9, "bold"), command=self.disconnect_all).pack(side="right", padx=(4, 12))
        tk.Button(r, text="⚡ 장비 모두 연결", bg="#1565c0", fg="white", activebackground="#1e88e5",
                  font=("맑은 고딕", 9, "bold"), command=self.connect_all).pack(side="right")
        self.dot = {}
        for k, name in (("n", "게이트 3 대"), ("e", "Vdd E3632A × 2")):
            d = tk.Label(r, text="○ %s" % name, bg=BG, fg="#ef9a9a", font=("맑은 고딕", 9, "bold"))
            d.pack(side="right", padx=6)
            self.dot[k] = (d, name)

        # ---- 맨 아래 (모든 탭 공통): 기록 - 로그는 여기에만
        lf = ttk.LabelFrame(box, text=" 기록 ", padding=4)
        lf.pack(side="bottom", fill="x", padx=8, pady=(4, 8))
        self.log = tk.Text(lf, height=7, font=("Consolas", 9))
        self.log.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(lf, command=self.log.yview)
        sb.pack(side="right", fill="y")
        self.log.configure(yscrollcommand=sb.set)
        self.log.tag_configure("err", foreground="#c62828")
        self.log.tag_configure("ok", foreground="#2e7d32")

        nb = ttk.Notebook(box)
        nb.pack(side="top", fill="both", expand=True, padx=8, pady=(2, 0))
        main = ttk.Frame(nb)
        setp = ttk.Frame(nb)
        nb.add(main, text="  메인 (모니터링 · BIAS)  ")
        nb.add(setp, text="  설정 (연결 · 이상 감시 · 바이어스)  ")
        self.nb = nb

        # ================= 메인 탭: 왼쪽 전류 모니터링 65 % · 오른쪽 BIAS 35 %
        main.columnconfigure(0, weight=65, uniform="col")
        main.columnconfigure(1, weight=35, uniform="col")
        main.rowconfigure(0, weight=1)
        mf = ttk.LabelFrame(main, text=" 전류 모니터링 ", padding=6)
        mf.grid(row=0, column=0, sticky="nsew", padx=(0, 4), pady=6)
        scr = tk.Frame(mf, bg=LCD, bd=2, relief="sunken")
        scr.pack(side="top", fill="x")
        vr = tk.Frame(scr, bg=LCD)
        vr.pack(fill="x", padx=8, pady=(6, 2))
        tk.Label(vr, text=" Vdd ", bg="#ffb300", fg="black", font=("맑은 고딕", 10, "bold")).pack(side="left")
        self.m_vdd_o = tk.Label(vr, text=" OFF ", bg="#333", fg="#999", font=("Consolas", 10, "bold"))
        self.m_vdd_o.pack(side="left", padx=6)
        self.m_vdd_i = tk.Label(vr, text="---", bg=LCD, fg="#4fc3f7", font=("Consolas", 30, "bold"), anchor="e")
        self.m_vdd_i.pack(side="right")
        self.m_vdd_v = tk.Label(vr, text="---", bg=LCD, fg="#ffd54a", font=("Consolas", 18, "bold"), anchor="e")
        self.m_vdd_v.pack(side="right", padx=(0, 20))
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
            v = tk.Label(cell, text="---", bg=LCD, fg=col, font=("Consolas", 14, "bold"), anchor="e")
            v.pack(fill="x", padx=4, pady=(3, 0))
            i = tk.Label(cell, text="---", bg=LCD, fg="#e0e0e0", font=("Consolas", 12, "bold"), anchor="e")
            i.pack(fill="x", padx=4, pady=(0, 3))
            self.m_g[c] = {"o": o, "v": v, "i": i}
        trf = ttk.Frame(mf)
        trf.pack(side="top", fill="both", expand=True, pady=(4, 0))
        self.box_trend = trf
        self.build_trend(trf)                      # Vdd 전류 추이 (최근 60 초) · 최대 Id 선 - 창 크기에 맞춰 늘어남
        self.trend_cv.configure(height=330)

        bx = tk.Frame(main, bg=BG, bd=2, relief="ridge")
        bx.grid(row=0, column=1, sticky="nsew", padx=(4, 0), pady=6)
        tk.Label(bx, text="BIAS", bg=BG, fg="white", font=("Arial", 13, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        for txt, bg_, act, cmd in (("ON", "#2e7d32", "#43a047", self.power_on),
                                   ("OFF", "#455a64", "#607d8b", self.power_off)):
            tk.Button(bx, text=txt, bg=bg_, fg="white", activebackground=act, font=("Arial", 20, "bold"), bd=3,
                      relief="raised", command=cmd).pack(fill="x", padx=10, pady=4)
        self.lbl_seq = tk.Label(bx, text="대기 - ON: 게이트 ON → Vdd 0 → 목표 V (쇼트 확인) → CA → DRV 게이트로 목표 Id",
                                bg=BG, fg="#cfd8dc", font=("맑은 고딕", 10, "bold"), anchor="w", justify="left",
                                wraplength=340)
        self.lbl_seq.pack(fill="x", padx=10, pady=(6, 4))
        self.lbl_seq.bind("<Configure>", lambda e: self.lbl_seq.configure(wraplength=max(160, e.width - 10)))
        sf_ = tk.Frame(bx, bg=BG)
        sf_.pack(fill="x", padx=8, pady=(0, 8))
        self.step_lbls = []
        for k_ in range(6):                        # 6 단계를 세로로 (좁은 칸)
            lb = tk.Label(sf_, text="", bg="#455a64", fg="#eceff1", font=("맑은 고딕", 9), pady=3, anchor="w",
                          justify="left")
            lb.pack(fill="x", pady=1)
            self.step_lbls.append(lb)
        self.show_steps((), None)
        for k_, lb in enumerate(self.step_lbls, 1):
            lb.bind("<Button-1>", lambda e, k_=k_: self.step_click(k_))
        self.lbl_mon = tk.Label(bx, text="", bg=BG, fg="#90a4ae", font=("맑은 고딕", 8), anchor="w", justify="left",
                                wraplength=340)
        self.lbl_mon.pack(side="bottom", fill="x", padx=10, pady=(0, 8))
        self.show_mon()
        for k_ in ("imax", "spike_pct", "spike_ma"):
            sq[k_].trace_add("write", lambda *a: self.show_mon())

        # ================= 설정 탭: 왼쪽 연결 · 이상 감시, 오른쪽 바이어스 설정
        setp.columnconfigure(0, weight=1, uniform="s")
        setp.columnconfigure(1, weight=1, uniform="s")
        tb = ttk.Frame(setp)                       # 설정 파일 저장 · 불러오기 (v1.5)
        tb.grid(row=0, column=0, columnspan=2, sticky="we", pady=(6, 0))
        tk.Button(tb, text="💾 설정 파일로 저장", bg="#37474f", fg="white", activebackground="#546e7a",
                  font=("맑은 고딕", 9, "bold"), command=self.export_settings).pack(side="left")
        tk.Button(tb, text="📂 설정 파일 불러오기", bg="#37474f", fg="white", activebackground="#546e7a",
                  font=("맑은 고딕", 9, "bold"), command=self.import_settings).pack(side="left", padx=4)
        self.lbl_setfile = ttk.Label(tb, text=s.get("pc_last_file", "") and "최근: " + os.path.basename(s.get("pc_last_file", "")),
                                     foreground="#607d8b")
        self.lbl_setfile.pack(side="left", padx=8)
        L, R = ttk.Frame(setp), ttk.Frame(setp)
        L.grid(row=1, column=0, sticky="nsew", padx=(0, 4), pady=6)
        R.grid(row=1, column=1, sticky="nsew", padx=(4, 0), pady=6)

        def row(par, items):
            f = ttk.Frame(par)
            f.pack(fill="x", pady=1)
            for it in items:
                if isinstance(it, tuple):
                    ttk.Entry(f, textvariable=it[0], width=it[1], justify="right").pack(side="left", padx=2)
                else:
                    ttk.Label(f, text=it).pack(side="left", padx=(2, 2))
            return f

        cf = ttk.LabelFrame(L, text=" 파워서플라이 연결 (5 대) ", padding=6)
        cf.pack(fill="x")
        ad = s.get("pc_addr") or self.split_old_addr()
        self.av = {k: tk.StringVar(value=str(ad.get(k, "DEMO"))) for k in ("vA", "vB", "drv", "pk", "ca")}
        self.av_ca_ch = tk.StringVar(value=str(ad.get("ca_ch", "1")))
        self.av_da_ch = tk.StringVar(value=str(ad.get("da_ch", "3")))
        rows = (("e", None, "Vdd", "#ffb300", "black"),
                ("e", "vA", "  앞  E3632A (1)", None, None), ("e", "vB", "  뒤  E3632A (2)", None, None),
                ("n", None, "게이트", "#90a4ae", "black"),
                ("n", "drv", "  DRV  E3631A (1) +6V", None, None), ("n", "pk", "  PK  E3631A (2)", None, None),
                ("n", "ca", "  CA  N6705C", None, None))
        r_ = 0
        for k, key, name, hbg, hfg in rows:
            if key is None:                           # 묶음 머리 + [연결] 버튼
                hf = ttk.Frame(cf)
                hf.grid(row=r_, column=0, columnspan=3, sticky="we", pady=(6 if r_ else 0, 1))
                tk.Label(hf, text=" %s " % name, bg=hbg, fg=hfg, font=("맑은 고딕", 9, "bold")).pack(side="left")
                b = ttk.Button(hf, text="연결", width=9, command=lambda k=k: self.connect(k))
                b.pack(side="right")
                if k == "e":
                    self.btn_e = b
                else:
                    self.btn_n = b
            else:
                ttk.Label(cf, text=name, width=20).grid(row=r_, column=0, sticky="w", pady=1)
                ttk.Entry(cf, textvariable=self.av[key], width=24).grid(row=r_, column=1, sticky="we", padx=4)
                if key == "ca":
                    cc = ttk.Frame(cf)
                    cc.grid(row=r_, column=2, sticky="w")
                    ttk.Label(cc, text="CH").pack(side="left")
                    ttk.Entry(cc, textvariable=self.av_ca_ch, width=3, justify="right").pack(side="left")
            r_ += 1
        da = ttk.Frame(cf)
        da.grid(row=r_, column=0, columnspan=3, sticky="we", pady=(2, 0))
        ttk.Label(da, text="  드라이버 앰프 전원 N6705C CH").pack(side="left")
        ttk.Entry(da, textvariable=self.av_da_ch, width=3, justify="right").pack(side="left", padx=2)
        ttk.Label(da, text="(게이트 켤 때 맨 먼저 ON · 다 끈 뒤 OFF · 0 = 안 씀)", foreground="#666").pack(side="left")
        r_ += 1
        pk = ttk.Frame(cf)
        pk.grid(row=r_, column=0, columnspan=3, sticky="we", pady=(2, 0))
        ttk.Label(pk, text="  PK 게이트 출력").pack(side="left")
        self.var_pk_out = tk.StringVar(value=s.get("pc_pk_out", "P6V"))
        site2.PK_OUT = self.var_pk_out.get()
        for val, txt in (("P6V", "+6V"), ("P25V", "+25V")):
            ttk.Radiobutton(pk, text=txt, value=val, variable=self.var_pk_out, command=self.pick_pk).pack(side="left", padx=2)
        ttk.Label(pk, text="(게이트가 꺼져 있을 때만 바뀜)", foreground="#666").pack(side="left")
        r_ += 1
        vm = ttk.Frame(cf)
        vm.grid(row=r_, column=0, columnspan=3, sticky="we", pady=(4, 0))
        sv = s.get("site2_vmax") or [24.0, 24.5]
        self.var_vmA = tk.StringVar(value="%g" % float(sv[0]))
        self.var_vmB = tk.StringVar(value="%g" % float(sv[1]))
        self.var_vsum = tk.StringVar(value="%g" % float(s.get("site2_vsum", 50.0)))
        for t_ in ("  Vdd 앞 최대", (self.var_vmA, 5), "V (먼저) · 뒤 최대", (self.var_vmB, 5), "V · 합 상한", (self.var_vsum, 4), "V"):
            if isinstance(t_, tuple):
                ttk.Entry(vm, textvariable=t_[0], width=t_[1], justify="right").pack(side="left", padx=2)
            else:
                ttk.Label(vm, text=t_).pack(side="left")
        ttk.Button(vm, text="적용", width=5, command=self.apply_vmax).pack(side="left", padx=4)
        r_ += 1
        bf = ttk.Frame(cf)
        bf.grid(row=r_, column=0, columnspan=3, sticky="we", pady=(6, 0))
        ttk.Button(bf, text="장비 찾기 (주소 자동 입력)", command=self.scan).pack(side="left")
        ttk.Label(bf, text="예 GPIB0::6::INSTR · 장비 없이: DEMO", foreground="#666").pack(side="left", padx=6)
        cf.columnconfigure(1, weight=1)
        r_ += 1
        rr = ttk.Frame(cf)
        rr.grid(row=r_, column=0, columnspan=3, sticky="we", pady=(4, 0))
        ttk.Label(rr, text="읽기 간격").pack(side="left")
        ttk.Entry(rr, textvariable=self.var_dt, width=5, justify="right").pack(side="left", padx=2)
        ttk.Label(rr, text="초 (연결하면 자동으로 계속 읽음)").pack(side="left")
        self.lbl_rate2 = ttk.Label(rr, text="", foreground="#1f4f8f")
        self.lbl_rate2.pack(side="right")
        self.apply_vmax(quiet=True)

        ff = ttk.LabelFrame(L, text=" 이상 전류 감시 → 감지하면 바로 안전 OFF (게이트 기본값 → Vdd 0 V) ", padding=6)
        ff.pack(fill="x", pady=(8, 0))
        row(ff, ["Vdd 최대 전류", (sq["imax"], 6), "A 넘으면 OFF"])
        row(ff, ["Vdd 급상승", (sq["spike_pct"], 5), "% 이상 그리고", (sq["spike_ma"], 6), "mA 이상 오르면 OFF"])
        row(ff, ["게이트 오차 >", (sq["gtol"], 6), "V,   게이트 전류 >", (sq["gimax"], 5), "mA 면 OFF"])
        ttk.Label(ff, text="※ 바이어스 ON 상태에서 읽을 때마다 확인 · Vdd 가 켜져 있는데 게이트가 꺼지면 Vdd 바로 0 V · OFF",
                  foreground="#666", wraplength=520, justify="left").pack(anchor="w", pady=(2, 0))

        sl = ttk.LabelFrame(R, text=" 안전 한계 (이 범위 밖으로는 설정 안 함) ", padding=6)
        sl.pack(fill="x", pady=(8, 0))
        row(sl, ["Vdd 최대", (lim["vdd_max"], 5), "V,  전류 제한", (lim["vdd_imax"], 5), "A"])
        row(sl, ["게이트", (lim["g_min"], 5), "~", (lim["g_max"], 5), "V,  전류 제한", (lim["g_imax"], 5), "A"])

        g = ttk.LabelFrame(R, text=" 바이어스 설정 ", padding=6)
        g.pack(fill="x", before=sl)
        sl.pack_configure(pady=(8, 0))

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
        row(g, ["CA · DRV 게이트를", (sq["off_g"], 6), "V 까지 올림"])
        row(g, ["→ 0 V 에서", (sq["off_w1"], 4), "초 → Vdd OFF →", (sq["off_w2"], 4), "초 → 게이트 OFF"])
        head("ON 순서 중 이상 판정", "#c62828")
        row(g, ["게이트 내리기 전 Vdd ≥", (sq["short"], 5), "mA 면 쇼트"])
        row(g, ["Vdd 올리는 동안 전류 제한", (sq["ramp_ilim"], 4), "mA (0 = 안 씀)"])
        row(g, ["게이트 조정 중 전류가 목표 ×", (sq["over"], 4), "넘으면 이상"])

    def show_mon(self):
        """BIAS 칸 아래: 지금 감시 기준 한 줄 (설정 탭에서 바꿈)"""
        try:
            self.lbl_mon.configure(text="이상 전류 감시: Vdd > %s A  또는  급상승 ≥ %s %% · %s mA  → 바로 안전 OFF\n(기준은 [설정] 탭)" % (
                self.sq["imax"].get(), self.sq["spike_pct"].get(), self.sq["spike_ma"].get()))
        except (tk.TclError, AttributeError, KeyError):
            pass

    def fit_window(self):
        """시작 창: 스크롤 없이 다 보이는 크기 (화면보다 크면 그래프 높이를 줄임)"""
        root = self.root
        root.update_idletasks()
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        need_h = root.winfo_reqheight()
        room = sh - 90                              # 작업 표시줄 · 제목줄
        if need_h > room:
            h0 = int(float(self.trend_cv.cget("height") or 330))
            self.trend_cv.configure(height=max(140, h0 - (need_h - room)))
            root.update_idletasks()
            need_h = root.winfo_reqheight()
        w = min(max(root.winfo_reqwidth(), 1240), sw - 40)
        h = min(need_h, room)
        root.geometry("%dx%d+%d+%d" % (w, h, max(0, (sw - w) // 2), max(0, (sh - h - 60) // 2)))
        root.minsize(min(w, 1000), min(h, 640))

    # ------------------------------------------------ 장비 5 대 → psu_panel 의 Vdd 1 대 · 게이트 1 대 주소
    def split_old_addr(self):
        """예전 설정 (주소 두 칸) 이 있으면 5 칸으로 나눔"""
        out = {}
        a, _m = site2.split_addr(self.var_e.get() if hasattr(self, "var_e") else "")
        if a:
            out["vA"], out["vB"] = a
        g = site2.gate_addr(self.var_n.get() if hasattr(self, "var_n") else "")
        if g:
            out.update(drv=g["DRV"], pk=g["PK"], ca=g["N6705C"], ca_ch=g.get("CA_CH", "1"), da_ch=g.get("DA_CH", "3"))
        return out

    @staticmethod
    def norm_addr(a):
        """숫자만 넣으면 GPIB0::숫자::INSTR · 그 밖은 psu_panel 의 흔한 오타 고침 (GPIBO → GPIB0 · ::INSTR 빠짐)"""
        a = (a or "").strip()
        if a.isdigit():
            return "GPIB0::%s::INSTR" % a
        if a.upper().startswith("DEMO"):
            return a
        return P.fix_addr(a)

    def addr_dict(self):
        d = {}
        for k, v in self.av.items():
            a = self.norm_addr(v.get())
            if a != v.get().strip() and a:
                v.set(a)
            d[k] = a
        d["ca_ch"], d["da_ch"] = self.av_ca_ch.get().strip() or "1", self.av_da_ch.get().strip() or "3"
        return d

    def compose(self):
        """5 칸 → var_e ('앞 + 뒤' 직렬) · var_n ('N6705C=…, DRV=…, PK=…, CA_CH=…, DA_CH=…')"""
        d = self.addr_dict()
        self.var_e.set("%s + %s" % (d["vA"], d["vB"]))
        self.var_n.set("N6705C=%s, DRV=%s, PK=%s, CA_CH=%s, DA_CH=%s" % (d["ca"], d["drv"], d["pk"], d["ca_ch"], d["da_ch"]))

    def connect(self, k):
        if self.inst.get(k) is None:
            d = self.addr_dict()
            need = ("vA", "vB") if k == "e" else ("drv", "pk", "ca")
            if not all(d[x] for x in need):
                P.App.handle(self, ("log", "%s 주소를 모두 넣으세요 (장비 없이: DEMO)" % ("Vdd 2 대" if k == "e" else "게이트 3 대"), "err"))
                return
            self.compose()
            self.apply_vmax(quiet=True)
        P.App.connect(self, k)

    def diag_connect(self, k):
        """연결 실패 때: 그 묶음 장비를 한 대씩 열어 보고 (*IDN?) 결과를 기록에 · VISA 가 보는 주소 목록도"""
        d = self.addr_dict()
        items = ((("Vdd 앞 E3632A (1)", d["vA"]), ("Vdd 뒤 E3632A (2)", d["vB"])) if k == "e" else
                 (("DRV E3631A (1)", d["drv"]), ("PK E3631A (2)", d["pk"]), ("CA N6705C", d["ca"])))

        def job():
            self.post("log", "── 연결 확인: 한 대씩 ──", "err")
            for nm, a in items:
                if a.upper().startswith("DEMO"):
                    self.post("log", "  ✔ %s  %s (데모)" % (nm, a), "ok")
                    continue
                x = None
                try:
                    if self.visa.rm is None:
                        raise RuntimeError(self.visa.err or "VISA 없음")
                    x = self.visa.rm.open_resource(a)
                    x.timeout = 3000
                    x.read_termination = "\n"
                    x.write_termination = "\n"
                    idn = x.query("*IDN?").strip()
                    self.post("log", "  ✔ %s  %s → %s" % (nm, a, idn), "ok")
                except Exception as e:
                    self.post("log", "  ✖ %s  %s → %s" % (nm, a, str(e)[:110]), "err")
                finally:
                    try:
                        if x is not None:
                            x.close()
                    except Exception:
                        pass
            try:
                lst = self.visa.list() if self.visa.rm is not None else []
                self.post("log", "  VISA 가 보는 주소: %s" % (", ".join(lst) if lst else "없음 (케이블 · GPIB 어댑터 · Keysight IO Libraries 확인)"))
            except Exception as e:
                self.post("log", "  VISA 주소 목록 실패: %s" % e, "err")
        self.worker.tasks.put(job)

    def connect_all(self):
        self.compose()
        P.App.connect_all(self)

    def apply_vmax(self, quiet=False):
        """Vdd 직렬 2 대: 앞 · 뒤 장비 각각 최대 · 합 상한 (site2.VMAX · VSUM) - 연결돼 있으면 지금 설정도 그 안으로"""
        try:
            a, b, t = float(self.var_vmA.get()), float(self.var_vmB.get()), float(self.var_vsum.get())
        except ValueError:
            P.App.handle(self, ("log", "Vdd 최대: 숫자를 넣으세요", "err"))
            return
        if not (0 < a <= 30 and 0 < b <= 30 and 0 < t <= 60):
            P.App.handle(self, ("log", "Vdd 최대: 한 대 0 ~ 30 V (E3632A 30 V 범위) · 합 0 ~ 60 V", "err"))
            return
        site2.VMAX = [a, b]
        site2.VSUM = t
        self.s["site2_vmax"], self.s["site2_vsum"] = [a, b], t
        e = self.inst.get("e")
        if isinstance(e, site2.DualPSU):
            self.worker.tasks.put(lambda: [e.clamp(i) for i in (0, 1)])
        if not quiet:
            P.App.handle(self, ("log", "Vdd 최대: 앞 %.2f V · 뒤 %.2f V · 합 상한 %.2f V → 최대 Vdd %.2f V"
                                % (a, b, t, min(a + b, t)), "ok"))

    def pick_pk(self):
        """PK 게이트 출력 (E3631A (2) +6V · +25V) - 게이트가 꺼져 있을 때만"""
        val = self.var_pk_out.get()
        gm = site2.CURRENT_GATE if self.inst.get("n") is not None else None
        if gm is None:
            site2.PK_OUT = val
            self.s["pc_pk_out"] = val
            return

        def job():
            if gm.set_pk_out(val):
                site2.PK_OUT = val
                self.s["pc_pk_out"] = val
                self.post("log", "PK 게이트 출력: E3631A (2) %s" % ("+25V" if val == "P25V" else "+6V"), "ok")
            else:
                now = gm.out_of(gm.pk)
                self.post("log", "PK 게이트 출력을 못 바꿈 - 게이트가 켜져 있음 (바이어스 OFF 뒤에). 지금 %s"
                          % ("+25V" if now == "P25V" else "+6V"), "err")
                self.post("call", lambda: self.var_pk_out.set(now))
        self.worker.tasks.put(job)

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
        if kind == "found":                       # 장비 찾기: IDN 으로 5 칸 자동 입력 (같은 모델 2 대는 찾은 순서)
            P.App.handle(self, m)
            e32, e31, n67 = [], [], []
            for r, idn in m[1]:
                u = (idn or "").upper()
                if r.upper().startswith("DEMO"):
                    continue
                if "E3632" in u:
                    e32.append(r)
                elif "E3631" in u:
                    e31.append(r)
                elif "N67" in u:
                    n67.append(r)
            got = []
            for key, lst, i, nm in (("vA", e32, 0, "Vdd 앞"), ("vB", e32, 1, "Vdd 뒤"), ("drv", e31, 0, "DRV"),
                                    ("pk", e31, 1, "PK"), ("ca", n67, 0, "CA")):
                if len(lst) > i:
                    self.av[key].set(lst[i])
                    got.append("%s = %s" % (nm, lst[i]))
            P.App.handle(self, ("log", "주소 자동 입력: " + (", ".join(got) if got else "찾은 장비 없음 (DEMO 로 시험 가능)"),
                                "ok" if got else "err"))
            if len(e32) > 1 or len(e31) > 1:
                P.App.handle(self, ("log", "※ 같은 모델 2 대 (E3632A · E3631A) 는 앞 / 뒤 · DRV / PK 가 바뀌었을 수 있음 - 연결 전 꼭 확인", "err"))
            return
        if kind == "seq" and "RF 측정" in str(m[1]):   # 이 프로그램은 RF 측정 없음 → 문구만 뺌
            m = (m[0], str(m[1]).replace("  → RF 측정 시작", "").replace("→ RF 측정 시작", ""), m[2])
        P.App.handle(self, m)
        try:
            if kind == "conn":                   # 맨 위 연결 상태 (연결하면 psu_panel 이 바로 계속 읽기 시작)
                d, name = self.dot[m[1]]
                d.configure(text=("● %s" if m[2] else "○ %s") % name, fg="#a5d6a7" if m[2] else "#ef9a9a")
            if kind == "conn" and not m[2] and str(m[3]).startswith("연결 실패"):
                self.diag_connect(m[1])          # 어느 장비 주소가 문제인지 하나씩 확인
            if kind == "conn" and not m[2]:      # 해제: 그 장비 값 지움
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
    def collect_settings(self):
        """지금 화면의 설정 전부 (주소 5 칸 · 바이어스 설정 · 감시 기준 · 안전 한계 · Vdd 최대 · PK 출력 · 읽기 간격)"""
        self.compose()
        d = dict(self.get_settings())
        d["psu_dt"] = self.var_dt.get()
        d["pc_addr"] = self.addr_dict()
        d["pc_pk_out"] = self.var_pk_out.get()
        try:
            d["site2_vmax"] = [float(self.var_vmA.get()), float(self.var_vmB.get())]
            d["site2_vsum"] = float(self.var_vsum.get())
        except ValueError:
            d["site2_vmax"], d["site2_vsum"] = list(site2.VMAX), site2.VSUM
        return d

    def export_settings(self):
        """[💾 설정 파일로 저장] - 지금 설정을 .json 파일로 (다른 PC · 다른 샘플용으로 보관)"""
        last = self.s.get("pc_last_file", "")
        path = filedialog.asksaveasfilename(
            parent=self.root, title="설정 파일로 저장", defaultextension=".json",
            initialdir=os.path.dirname(last) if last else os.path.expanduser("~"),
            initialfile="PAM_Power_설정_%s.json" % time.strftime("%Y%m%d_%H%M"),
            filetypes=(("PAM Power Control 설정", "*.json"), ("모든 파일", "*.*")))
        if not path:
            return
        d = {"app": APP_NAME, "ver": APP_VER, "saved": time.strftime("%Y-%m-%d %H:%M:%S")}
        d.update(self.collect_settings())
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
        except Exception as e:
            P.App.handle(self, ("log", "설정 파일 저장 실패: %s" % e, "err"))
            return
        self.s["pc_last_file"] = path
        self.lbl_setfile.configure(text="저장: " + os.path.basename(path))
        P.App.handle(self, ("log", "설정 파일 저장: %s" % path, "ok"))

    def import_settings(self):
        """[📂 설정 파일 불러오기] - 화면 칸에만 넣음 (장비에는 다음 [ON] · [연결] 때 적용)"""
        if self.seq_running:
            messagebox.showwarning(P.APP, "전원 순서가 진행 중입니다. 끝난 뒤 불러오세요.")
            return
        last = self.s.get("pc_last_file", "")
        path = filedialog.askopenfilename(
            parent=self.root, title="설정 파일 불러오기",
            initialdir=os.path.dirname(last) if last else os.path.expanduser("~"),
            filetypes=(("PAM Power Control 설정", "*.json"), ("모든 파일", "*.*")))
        if not path:
            return
        try:
            with open(path, encoding="utf-8-sig") as f:
                d = json.load(f)
            if not isinstance(d, dict) or not any(k.startswith(("seq_", "psu_", "pc_")) for k in d):
                raise ValueError("PAM Power Control 설정 파일이 아님")
        except Exception as e:
            messagebox.showerror(P.APP, "설정 파일을 읽지 못했습니다.\n%s\n\n%s" % (path, e))
            return
        n = self.apply_settings(d)
        self.s["pc_last_file"] = path
        self.lbl_setfile.configure(text="불러옴: " + os.path.basename(path))
        P.App.handle(self, ("log", "설정 파일 불러옴 (%d 개 칸): %s" % (n, path), "ok"))
        if self.inst["e"] is not None or self.inst["n"] is not None:
            P.App.handle(self, ("log", "※ 장비가 연결된 상태: 주소 · 채널 바뀐 것은 [모두 해제] → [모두 연결] 뒤에, "
                                       "바이어스 값은 다음 [ON] 때 적용", "err"))

    def apply_settings(self, d):
        n = 0
        for k, v in self.sq.items():
            if "seq_" + k in d:
                v.set(str(d["seq_" + k]))
                n += 1
        for k, v in self.lim.items():
            if "psu_" + k in d:
                v.set(str(d["psu_" + k]))
                n += 1
        if "psu_dt" in d:
            self.var_dt.set(str(d["psu_dt"]))
            n += 1
        ad = d.get("pc_addr") or {}
        for k, v in self.av.items():
            if k in ad:
                v.set(str(ad[k]))
                n += 1
        if "ca_ch" in ad:
            self.av_ca_ch.set(str(ad["ca_ch"]))
        if "da_ch" in ad:
            self.av_da_ch.set(str(ad["da_ch"]))
        if d.get("pc_pk_out") in ("P6V", "P25V"):
            self.var_pk_out.set(d["pc_pk_out"])
            self.pick_pk()
            n += 1
        vm = d.get("site2_vmax")
        if isinstance(vm, (list, tuple)) and len(vm) == 2:
            self.var_vmA.set("%g" % float(vm[0]))
            self.var_vmB.set("%g" % float(vm[1]))
            n += 2
        if "site2_vsum" in d:
            self.var_vsum.set("%g" % float(d["site2_vsum"]))
            n += 1
        self.apply_vmax(quiet=True)
        try:
            self.show_idq()
            self.show_mon()
        except Exception:
            pass
        return n

    def save_settings(self):
        try:
            d = dict(self.s)
            d.update(self.collect_settings())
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
    root = tk.Tk()
    root.option_add("*Font", ("맑은 고딕", 9))
    s = load_settings()
    s.setdefault("seq_vdd", "48.5")                  # Site2 구성 기본: 24 V + 24.5 V
    frame = ttk.Frame(root)                         # 스크롤 없는 창 (psu_panel 을 '안에 넣는' 방식으로 씀)
    frame.pack(fill="both", expand=True)
    app = PowerControl(root, container=frame, settings=s)
    P.APP = "PAM Power Control"                    # 확인 창 제목 (psu_panel 이 안에 넣을 때 바꾼 이름을 되돌림)
    root.title("%s %s - PAM 전원 ON / OFF · 이상 전류 감시 (Vdd E3632A × 2 · 게이트 E3631A × 2 + N6705C)" % (APP_NAME, APP_VER))
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    app.fit_window()
    try:
        ico = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "pam_power.ico")
        if os.path.exists(ico):
            root.iconbitmap(ico)
    except Exception:
        pass
    root.mainloop()


if __name__ == "__main__":
    main()
