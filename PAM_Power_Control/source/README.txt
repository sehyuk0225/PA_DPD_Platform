PAM_Power_Control v1.4.1  (JSH)
================================

v1.4.1: v1.4 가 시작하자마자 "name 'frame' is not defined" 로 안 열리던 것 고침 (기능은 v1.4 와 같음)

v1.4: 장비 5 대 (PA Bench Monitor Site2 와 같은 구성 · site2.py 를 Site2 v1.4.98 에서 가져옴)
      Vdd    = E3632A (1) 앞 + E3632A (2) 뒤 직렬 - 앞 최대 24 V · 뒤 최대 24.5 V → 48.5 V
               올릴 땐 앞 장비 먼저 (24 V 까지) → 뒤 장비 · 내릴 땐 반대 · 한 대도 자기 최대를 안 넘음 · 합 상한 50 V
      게이트 = DRV: E3631A (1) +6V · CA: N6705C CH1 · PK: E3631A (2) +6V (또는 +25V)
               드라이버 앰프 전원 N6705C CH3: 게이트 켤 때 맨 먼저 ON · 다 끈 뒤 맨 마지막 OFF (0 = 안 씀)
      [설정] 탭: 주소 5 칸 · CA 채널 · 드라이버 앰프 채널 · PK 출력 (+6V / +25V) · Vdd 앞 / 뒤 최대 · 합 상한
      [장비 찾기]: E3632A 2 대 → 앞 / 뒤, E3631A 2 대 → DRV / PK, N6705C → CA 순서로 자동 입력 (같은 모델은 꼭 확인)
      프로그램 안 (바이어스 순서 · 감시) 은 Vdd 1 대 · 게이트 1 대 (CH1 DRV · CH2 CA · CH3 PK) 로 봄 → psu_panel.py 그대로
      기본 Vdd 목표 48.5 V (예전 설정이 있으면 그 값)

v1.3: 탭으로 정리 - [메인] 왼쪽 전류 모니터링 · 오른쪽 BIAS ON/OFF · [설정] 연결 · 이상 전류 감시 · 안전 한계 · 바이어스 설정
      맨 위 (모든 탭): 상태 등 · 장비 연결 상태 ● / ○ · [⚡ 장비 모두 연결] · [✕ 장비 모두 해제] · [■ 긴급 정지]
      맨 아래 (모든 탭): 기록 - 로그는 여기에만 · 시작 창은 스크롤 없이 다 보이는 크기 (화면이 작으면 그래프 높이를 줄여 맞춤)

v1.2: 왼쪽 전류 모니터링 칸 65 % · 오른쪽 BIAS 칸 35 % (30 % 줄임) · Vdd 전류 그래프 높이 120 → 360

v1.1: 화면 두 칸 (왼쪽 = 전류 모니터링 · 이상 감시, 오른쪽 = BIAS ON/OFF · 바이어스 설정) · [⚡ 장비 모두 연결] · [✕ 장비 모두 해제]
      (바이어스가 켜진 채 해제하면 한 번 더 확인 - 해제하면 감시 멈춤)

목적: PAM 전원 (바이어스) 을 ON / OFF 하고, 이상 전류를 감지하면 바로 안전하게 OFF.

바탕: PA Bench Monitor v2.5.83 (github.com/jaybaek-git/Works, rto-current-meter) 의 파워서플라이 부분.
  · psu_panel.py          = 원본 v2.5.83 그대로 (연결 · 바이어스 ON/OFF 순서 · 감시 · 안전 OFF 동작 전부)
  · site2.py             = Site2 v1.4.98 에서 가져옴 (E3632A × 2 · E3631A × 2 + N6705C 를 장비 2 대처럼) · 드라이버 앰프 채널 0 = 안 씀 만 더함
  · pam_power_control.py  = 새 화면 (측정 · DPD · 그래프 창 등은 모두 뺌, 바이어스만)

장비
  · Keysight E3632A × 2   드레인 Vdd (직렬)
  · Keysight E3631A × 2   게이트 DRV (+6V) · PK (+6V / +25V) - 게이트는 반대 (음전압) 로 연결
  · Keysight N6705C       게이트 CA (CH1) · 드라이버 앰프 전원 (CH3)
  · GPIB / LAN / USB - VISA (Keysight IO Libraries 또는 NI-VISA) 필요
  · 장비 없이 화면 시험: 주소 칸에 DEMO

실행
  · 바로 실행 (Python 있을 때):  run_without_build.bat   (처음 한 번: python -m pip install pyvisa)
  · EXE 만들기:                 build_exe.bat  →  dist\PAM_Power_Control_v1.4.1\PAM_Power_Control_v1.4.1.exe
                                                  dist\PAM_Power_Control_v1.4.1-win64.zip (다른 PC 용)

화면 (v1.1: 1 · 2 맨 위 · 왼쪽 4 · 5 · 오른쪽 3 · 6 · 맨 아래 7)
  1. 맨 위        상태 등 (OFF / 진행 중 / ON / 이상) · [■ 긴급 정지] (게이트 기본값 → Vdd 0 V)
  2. 파워서플라이 연결   E36155A · N6705C 주소 + [연결] · [⚡ 장비 모두 연결] · [✕ 장비 모두 해제] · [장비 찾기 (주소 자동 입력)]
                         연결하면 바로 계속 읽기 시작 (감시는 읽을 때만 동작)
  3. BIAS         [ON]  게이트 ON → Vdd 0 → 목표 V (쇼트 확인) → CA → DRV 게이트로 목표 Id (6 단계 칩)
                  [OFF] CA · DRV 게이트 올림 → Vdd 0 V → Vdd OFF → 게이트 OFF
  4. 전류 모니터링  Vdd 전압 · 전류 (크게) · 게이트 CH1~3 전압 · 전류 · 출력 · Vdd 전류 추이 (최근 60 초, 최대 Id 선)
  5. 이상 전류 감시 (바이어스 ON 상태에서 읽을 때마다)
        Vdd 전류 > 최대 Id  ·  급상승 (≥ % 그리고 ≥ mA)  ·  게이트 오차 / 게이트 전류 이상
        → 빨간 경고 창 + 바로 안전 OFF (게이트 기본값으로 올림 → Vdd 0 V 까지 빠르게)
        Vdd 가 켜져 있는데 게이트가 꺼지면 (장비 앞면에서 바꿔도) Vdd 를 바로 0 V · OFF
  6. 바이어스 설정 (눌러서 펼치기)  게이트 기본값 · 목표 전류 (CA, DRV) · Vdd 목표 · 스텝 · OFF 순서 ·
        ON 순서 중 이상 판정 (쇼트 · 전류 제한) · 안전 한계
  7. 기록

설정은 끝낼 때 %APPDATA%\PAM_Power_Control\settings.json 에 저장 (주소 · 바이어스 설정 · 감시 한계).
바이어스가 켜진 채로 끝내려 하면 한 번 더 묻습니다 (끝내면 감시도 멈춤).
