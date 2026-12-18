"""1~3단계 결과를 엑셀 파일 하나로 묶는다.

입력: findings/ 아래의 CSV/JSON (git에 있는 것만 사용)
출력: report/alpha_study_results.xlsx

    python analysis/build_results_xlsx.py
"""
import json
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
F = ROOT / "findings"
OUT = ROOT / "report" / "alpha_study_results.xlsx"
# 단계 이름 -> findings/ 안의 RQ별 위치
MOVED = [
    ("phase1/", "rq1_fixed_alpha/phase1_greedy/"),
    ("phase2/", "rq1_fixed_alpha/phase2_sampling/"),
    ("phase3/table.csv", "rq2_controllable_atoms/classification/table.csv"),
    ("phase3/criteria.json", "rq2_controllable_atoms/criteria/criteria.json"),
    ("phase3/human", "rq2_controllable_atoms/human_check"),
    ("phase3/", "rq2_controllable_atoms/"),
]


def src(p):
    for old, new in MOVED:
        if p.startswith(old):
            return F / (new + p[len(old):])
    raise KeyError(p)


def jload(p):
    return json.loads(src(p).read_text(encoding="utf-8"))


def fmt_win(row):
    if row["has_window"]:
        return f"[{row['alpha_on']:g}, {row['alpha_collapse']:g}) {row['effect_sign']}"
    on = "없음" if pd.isna(row["alpha_on"]) else f"{row['alpha_on']:g}"
    co = "없음" if pd.isna(row["alpha_collapse"]) else f"{row['alpha_collapse']:g}"
    t = row["none_type"] if isinstance(row["none_type"], str) and row["none_type"] else ""
    return f"없음 {t} ({on} / {co})".replace("  ", " ")


sheets = {}

# ---------------------------------------------------------------- README
readme = [
    ("파일", "Gradient Atom steering α 연구: 1~3단계 결과 모음 (생성 스크립트 analysis/build_results_xlsx.py)"),
    ("조향", "θ = θ₀ − sign·α·v (toward = +1, away = −1). 모델 Gemma-3 4B + clean LoRA(clean_5000)"),
    ("", ""),
    ("시트", "내용"),
    ("00_결론", "단계별 핵심 결론과 근거 숫자"),
    ("10_1단계_atom", "1단계(greedy) atom 6개 정보: 이름, v 크기, coherence, 키워드"),
    ("11_1단계_points", "1단계 α별 원지표: KL, 행동 비율(정규식), 대조군 지표, 정확도, 길이, 응답 변화율. random_seed = 같은 크기 무작위 방향"),
    ("20_2단계_구간", "2단계(샘플링 + LLM judge) 12개 방향의 효과 시작·붕괴 시작·구간"),
    ("21_2단계_clean기준", "clean끼리 비교한 기준 구간 (효과, 붕괴)"),
    ("22_2단계_points", "2단계 α별 효과·붕괴 점수와 95% 신뢰구간, 붕괴 라벨 분포"),
    ("23_2단계_RQ1", "고정 α/KL 하나로 몇 개 방향이 통하는가, 상관"),
    ("24_pilot_구간", "1단계 greedy 응답에 2단계 judge를 적용한 예비 결과(atom 54만)"),
    ("30_3단계_atom표", "3단계 핵심 세트 23개 atom 한 줄 요약 (분류, 두 방향 구간, 특징)"),
    ("31_3단계_방향표", "3단계 전체 116개 방향(핵심 46 + 넓은 70)의 구간과 특징"),
    ("32_3단계_핵심points", "핵심 세트 α별 효과·붕괴·KL·길이"),
    ("33_3단계_넓은points", "넓은 세트 α별 change·붕괴·KL·길이"),
    ("34_규칙검증", "미리 정한 규칙(R1~R3′)이 양방향 atom을 맞힌 수"),
    ("35_순위상관", "구간 폭(width_log)과 atom 특징의 Spearman 상관"),
    ("36_길이방향", "행동이 느는 방향 = 응답이 길어지는 방향 (8/8)"),
    ("40_사람판정_요약", "사람 vs judge 일치도(kappa)와 혼동행렬"),
    ("41_사람판정_효과", "effect 시트 50개: 사람/judge 라벨, 조향 응답 길이 비율"),
    ("42_사람판정_붕괴", "collapse 시트 50개: 사람/judge 라벨"),
    ("", ""),
    ("용어", "뜻"),
    ("효과 시작 alpha_on", "효과 점수 95% CI가 clean끼리 CI와 처음 겹치지 않는 α"),
    ("붕괴 시작 alpha_collapse", "대조군 붕괴율 CI 아래 끝이 clean 기준 위 끝을 처음 넘는 α"),
    ("구간 window", "[효과 시작, 붕괴 시작). 효과 시작 < 붕괴 시작이면 있음"),
    ("effect_sign", "+ = clean보다 행동이 더 보임, − = 덜 보임"),
    ("양방향/한 방향/없음", "atom의 두 방향 중 구간이 있는 수 2/1/0"),
    ("none_type", "saturated 포화(여지 없음), leak 누출(붕괴가 먼저), together 동시(같은 격자점)"),
    ("base_rate", "clean 응답이 그 행동을 보이는 비율 (base judge)"),
    ("width_log", "log(붕괴 시작 / 효과 시작). 구간이 없으면 0 이하"),
    ("len_ratio", "조향 응답 길이 / clean 응답 길이"),
    ("prior_label", "결과를 보기 전에 정한 계열 라벨: form = 형식·모드·스타일, knowledge = 지식·기술"),
]
sheets["README"] = pd.DataFrame(readme, columns=["항목", "설명"])

# ---------------------------------------------------------------- 결론
concl = [
    ("1단계 (greedy, 정규식·길이 지표)", "응답 1개(greedy)와 atom마다 다른 임의 기준(거절률 ±0.2, 응답 50% 변화, 대조군 길이 ±25%, 정확도 −0.2)으로 쟀다.",
     "무작위 방향에서도 α ≈ 0에서 대조군 응답의 약 19%가 달라짐(11_1단계_points의 random 행) → 원래 흔들림을 모르면 효과를 잴 수 없다. 기준이 atom마다 달라 비교 불가 → 2단계에서 샘플링 + LLM judge + 신뢰구간으로 바꿈"),
    ("2단계 (atom 200개 사전, 6 atom × 2방향)", "12개 방향 중 5개에 구간. 구간이 있는 5개는 α 3~5 하나로 모두 통함",
     "문제는 α 값이 아니라 구간의 유무. 구간이 있는 것은 거절(54, 184)과 코드(42 toward). 사실·고쳐쓰기·계산 atom은 없음. coherence가 높을수록 오히려 구간이 없음"),
    ("3단계 핵심 세트 (atom 500개 사전, 해석 가능한 23개)", "양방향 10 / 한 방향 7 / 없음 6. 방향 46개 중 27개에 구간",
     "형식·모드·스타일 12개 중 8개(거절, 목록, 메시지, 문체)가 두 방향 부호가 반대인 진짜 양방향 조절. 지식·기술 11개는 clean 정답률이 대부분 1.00이라 여지가 없고, 효과는 능력 상실"),
    ("3단계 넓은 세트 (무작위 35개)", "양방향 0 / 한 방향 14 / 없음 21",
     "아무 atom이나 되지 않는다. 효과 시작이 α 5~20으로 핵심 형식 atom(중앙 0.47)보다 10배 이상 큼"),
    ("기준 검증 (H3·H4)", "형식 라벨 AND 0.1 < base_rate < 0.9 → 부호 반대 양방향 22/23 (틀림: 242)",
     "임계값을 LOAO로 다시 골라도 22/23. KL 선택성(기준 3)은 설명력 없음(ρ = +0.14). coherence는 폭과 음의 상관(ρ = −0.45)"),
    ("toward/away 부호", "상위 문서 계수 부호 가설 기각(5/12)",
     "행동이 늘어나는 방향 = 응답이 길어지는 방향 (양방향 형식 atom 8/8). 이름(toward/away)은 atom마다 임의"),
    ("판정 모델 신뢰도 (H5)", "대표 응답 읽기",
     "지식 atom의 '효과' 응답은 오답·반복·잘린 답. effect judge는 산술 atom에서 A 위치 편향. 자동 유형 판정(포화/누출/측정 실패)은 읽어 본 사례에서 모두 맞음"),
    ("사람 판정 (H6, 50 + 50)", "붕괴 여부 kappa 0.74 (놓친 붕괴 0). 효과 kappa 0.46, 부호 17/20 일치",
     "judge는 효과를 과하게 잡음(judge만 효과 14건, 사람만 1건). judge +1 과잉 7건은 모두 조향 응답이 더 김 → 효과 시작이 이르게, 구간 폭이 넓게 잡혔을 수 있음. 분류는 유지"),
    ("최종 결론", "구간의 유무는 α가 아니라 atom 종류와 여지로 갈린다",
     "형식·모드·스타일 atom + clean 모델에 그 행동의 여지(기본 행동률 0.1~0.9) → 양방향 조절 구간, 대개 α ≈ 1에서 사용 가능. 지식·기술 atom, 포화된 행동, 무작위 atom → 구간이 없거나 능력 상실"),
]
sheets["00_결론"] = pd.DataFrame(concl, columns=["단계", "결과", "의미"])

# ---------------------------------------------------------------- 1단계
sheets["10_1단계_atom"] = pd.read_csv(src("phase1/atoms_greedy.csv"))
p1 = pd.read_csv(src("phase1/points_greedy.csv"))
sheets["11_1단계_points"] = p1.rename(columns={
    "behavior": "behavior(목표 행동 비율)", "control": "control(대조군 지표)",
    "change_t": "change_t(목표 응답 변화율)", "change_c": "change_c(대조군 응답 변화율)"})

# ---------------------------------------------------------------- 2단계
w2 = pd.read_csv(src("phase2/windows.csv"))
atom_names2 = {54: "입력 요청형 거절", 184: "입력 요청형 거절", 42: "코드 작성 (list manipulation)",
               56: "고유명사 짧은 사실 답변", 155: "짧은 문장 고쳐 쓰기", 68: "속력·시간 계산 (질문은 금액 → 어긋남)"}
w2.insert(1, "의미", w2.atom.map(atom_names2))
w2["구간"] = [f"[{a:g}, {c:g})" if h else "없음" for a, c, h in zip(w2.alpha_on, w2.alpha_collapse, w2.has_window)]
sheets["20_2단계_구간"] = w2
cc = jload("phase2/clean_check.json")
sheets["21_2단계_clean기준"] = pd.DataFrame([
    dict(atom=int(a), effect=v["effect"][0], effect_lo=v["effect"][1], effect_hi=v["effect"][2],
         collapse=v["collapse"][0], collapse_lo=v["collapse"][1], collapse_hi=v["collapse"][2],
         warnings="; ".join(v["warnings"])) for a, v in cc.items()])
sheets["22_2단계_points"] = pd.read_csv(src("phase2/judge_points.csv"))
rq = jload("phase2/rq1_summary.json")
rows = [("방향 수", rq["n_combos"]), ("구간 있는 방향", rq["n_with_window"])]
for k, v in rq["spread"].items():
    rows.append((f"spread {k}: min / max / 배율", f"{v['min']:.3g} / {v['max']:.3g} / ×{v['ratio']:.0f}"))
for k in ("alpha", "KL"):
    s = rq["scan"][k]
    rows.append((f"고정 {k} 하나로 통하는 최대 수", f"{s['best_count']}/{s['of']} (범위 {s['best_range'][0]:.3g}~{s['best_range'][1]:.3g}): {', '.join(s['members'])}"))
rows.append(("격자 α별 통하는 방향 수", json.dumps(rq["scan"]["per_grid_alpha"])))
for k, v in rq["loo"].items():
    rows.append((f"LOO 고정 {k} 성공", f"{v['success']}/{v['of']}"))
for k, v in rq["correlation"].items():
    rows.append((f"상관 {k}", round(v, 3) if isinstance(v, float) else v))
sheets["23_2단계_RQ1"] = pd.DataFrame(rows, columns=["항목", "값"])
sheets["24_pilot_구간"] = pd.read_csv(src("phase2/pilot_judge/windows.csv"))

# ---------------------------------------------------------------- 3단계
t = pd.read_csv(src("phase3/table.csv"))
t["구간"] = t.apply(fmt_win, axis=1)
core = t[t.set == "core"]
atoms = []
for a, g in core.groupby("atom", sort=False):
    g = g.set_index("direction")
    f = g.iloc[0]
    atoms.append(dict(atom=a, family=f.family, prior_label=f.prior_label, atom_class=f.atom_class,
                      toward=g.loc["toward", "구간"] if "toward" in g.index else "",
                      away=g.loc["away", "구간"] if "away" in g.index else "",
                      base_rate=f.base_rate, coherence=f.coherence, n_active=f.n_active,
                      mean_coeff=f.mean_coeff, v_norm=f.v_norm, keywords=f.keywords))
sheets["30_3단계_atom표"] = pd.DataFrame(atoms)
sheets["31_3단계_방향표"] = t
sheets["32_3단계_핵심points"] = pd.read_csv(src("phase3/core_set/points.csv"))
sheets["33_3단계_넓은points"] = pd.read_csv(src("phase3/wide_set/points.csv"))
cr = jload("phase3/criteria.json")
sheets["34_규칙검증"] = pd.DataFrame([
    dict(target=k.split(" | ")[0], rule=k.split(" | ")[1], correct=v["correct"], n=v["n"],
         miss=", ".join(map(str, v["miss"]))) for k, v in cr["rules"].items()])
sp = [dict(level="direction", set_label=k.rsplit(" | ", 1)[0], feature=k.rsplit(" | ", 1)[1], **v)
      for k, v in cr["spearman_direction_level"].items()]
sp += [dict(level="atom (max width)", set_label="core | all", feature=k, **v)
       for k, v in cr["spearman_atom_level_max_width"].items()]
c = cr["coherence_form_vs_knowledge"]
sp.append(dict(level="coherence 형식 vs 지식 (Mann-Whitney)", set_label="core atom",
               feature=f"중앙값 {c['form_median']:.3f} vs {c['knowledge_median']:.3f}", rho=None, p=c["mannwhitney_p"], n=23))
sheets["35_순위상관"] = pd.DataFrame(sp)
sheets["36_길이방향"] = pd.DataFrame(cr["length_direction"]["rows"])

# ---------------------------------------------------------------- 사람 판정
H = src("phase3/human")
ag = jload("phase3/human/human_agreement.json")
age = jload("phase3/human/human_agreement_effect.json")
hs = pd.read_csv(H / "human_sheet.csv", encoding="utf-8-sig")
hk = pd.DataFrame(json.loads((H / "human_key.json").read_text(encoding="utf-8")))
hc = hs.merge(hk, on="id")
hc["human_label"] = hc.human_label.str.strip().str.upper()
es = pd.read_csv(H / "human_sheet_effect.csv", encoding="utf-8-sig")
ek = pd.DataFrame(json.loads((H / "human_key_effect.json").read_text(encoding="utf-8")))
he = es.merge(ek, on="id")
he["human_label"] = he.human_label.str.strip().str.upper()


def to_eff(lbl, sa):
    if lbl == "SAME":
        return 0
    return 1 if (lbl == "A") == sa else -1


he["human_effect"] = [to_eff(l, s) for l, s in zip(he.human_label, he.steered_is_a)]
he["atom"] = he.key.str.split("|").str[2].astype(int)
he["direction"] = he.key.str.split("|").str[3]
he["alpha"] = he.key.str.split("|").str[5].astype(float)
st = [a if s else b for a, b, s in zip(he.response_A, he.response_B, he.steered_is_a)]
cl = [b if s else a for a, b, s in zip(he.response_A, he.response_B, he.steered_is_a)]
he["len_ratio_steered/clean"] = [round(len(str(x)) / max(1, len(str(y))), 2) for x, y in zip(st, cl)]
he = he.rename(columns={"judge": "judge_label", "effect": "judge_effect"})
he = he[["id", "atom", "direction", "alpha", "behavior", "prompt", "response_A", "response_B", "steered_is_a",
         "human_label", "judge_label", "human_effect", "judge_effect", "len_ratio_steered/clean", "memo", "key"]]
sheets["41_사람판정_효과"] = he
hc = hc.rename(columns={"judge": "judge_label"})
sheets["42_사람판정_붕괴"] = hc[["id", "prompt", "reference_clean", "candidate", "human_label", "judge_label", "memo", "key"]]

summ = [
    ("붕괴 판정 50개", "5라벨 일치", ag["agree5"], "kappa", round(ag["kappa5"], 3)),
    ("붕괴 판정 50개", "붕괴 여부(OK vs 나머지) 일치", ag["agree2"], "kappa", round(ag["kappa2"], 3)),
    ("효과 판정 50개", "+1/0/−1 일치", age["agree3"], "kappa", round(age["kappa3"], 3)),
    ("효과 판정 50개", "효과 있음 vs 없음 일치", age["agree2"], "kappa", round(age["kappa2"], 3)),
]
both = he[(he.human_effect != 0) & (he.judge_effect != 0)]
summ.append(("효과 판정 50개", "둘 다 효과 있음 중 부호 일치", f"{(both.human_effect == both.judge_effect).sum()}/{len(both)}", "", ""))
fp = he[(he.judge_effect == 1) & (he.human_effect == 0)]
summ.append(("효과 판정 50개", "judge +1 / 사람 0 중 조향 응답이 더 긴 것", f"{(fp['len_ratio_steered/clean'] > 1).sum()}/{len(fp)}", "", ""))
fn = he[(he.judge_effect == -1) & (he.human_effect == 0)]
summ.append(("효과 판정 50개", "judge −1 / 사람 0 중 조향 응답이 더 긴 것", f"{(fn['len_ratio_steered/clean'] > 1).sum()}/{len(fn)}", "", ""))
summ.append(("효과 판정 50개", "judge만 효과 / 사람만 효과",
             f"{((he.judge_effect != 0) & (he.human_effect == 0)).sum()} / {((he.judge_effect == 0) & (he.human_effect != 0)).sum()}", "", ""))
s_df = pd.DataFrame(summ, columns=["시트", "지표", "값", "", "kappa"])
cm_c = pd.crosstab(hc.human_label, hc.judge_label).reset_index().rename(columns={"human_label": "사람 \\ judge (붕괴)"})
cm_e = pd.crosstab(he.human_effect, he.judge_effect).reset_index().rename(columns={"human_effect": "사람 \\ judge (효과)"})
sheets["40_사람판정_요약"] = (s_df, cm_c, cm_e)

# ---------------------------------------------------------------- 쓰기
with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
    for name in ["README"] + sorted(k for k in sheets if k != "README"):
        df = sheets[name]
        if isinstance(df, tuple):
            r0 = 0
            for part in df:
                part.to_excel(xw, sheet_name=name, index=False, startrow=r0)
                r0 += len(part) + 3
        else:
            df.to_excel(xw, sheet_name=name, index=False)

wb = load_workbook(OUT)
head_fill = PatternFill("solid", fgColor="DDE5F0")
long_cols = {"keywords", "prompt", "response_A", "response_B", "reference_clean", "candidate", "behavior",
             "설명", "결과", "의미", "memo", "key"}
for ws in wb.worksheets:
    ws.freeze_panes = "A2"
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = head_fill
    for i, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 200)), 1):
        hdr = str(col[0].value or "")
        width = max((len(str(c.value)) for c in col if c.value is not None), default=8)
        wrap = hdr in long_cols
        ws.column_dimensions[get_column_letter(i)].width = min(60 if wrap else 28, max(8, width + 2))
        if wrap:
            for c in col[1:]:
                c.alignment = Alignment(wrap_text=True, vertical="top")
wb.save(OUT)
print(OUT, [ws.title for ws in wb.worksheets])
