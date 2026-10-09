"""回封 `assets/misc/ShellClientLua/ui_battleface/223a4a58….r`（对战表情：商城"使用"本地同步）。

⚠️ 依 `CONTRIBUTING.md`：
  - **源包 = `/storage/emulated/0/MT2/mcp/re0_apks/` 里最后修改时间最新的 APK**（脚本要求显式传入）；
  - `.r` 打包使用 `Gamma引擎相关/gamma_formats.py` 的 `parse_package`/`build_package`；
  - 妥协点（等长填充）已按约定标注 `HACKHACK`（见 `PAD_COMMENT`）。

约束：`assets/filelist_1.3.3.4.7.r` 记录该包 **col1=本地文件字节数=5550**（col2 是网络压缩字节数，与我们无关），
      故回封后**总长必须不变**：只改第 1 条记录并把它**精确填充到原长度 4297**。

用法：
  python build/make_ui_battleface_r.py <最新APK路径> [--out build/ui_battleface_223a4a58.r]
产物：等长 `.r`（可直接 `mt_apk_copy_entry` 进 edit session）。
"""
import argparse
import pathlib
import re
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, r"D:\粉刷匠大作战\2608新的逆向计划！\Gamma引擎相关")
import gamma_formats as gf  # noqa: E402

ENTRY = "assets/misc/ShellClientLua/ui_battleface/223a4a580f956e02c6bba85d07827d95.r"
OVERLAY = ROOT / "overlay" / "lua" / "misc" / "ShellClientLua" / "ui_battleface" / "CWndBattleFaceItem.lua"

# HACKHACK 2610100000 re0-dev: 等长回封的填充注释——filelist 记录了该 .r 的字节数(5550)，
#   为不改 filelist / 不触发资源重校验，用尾部 `--` 注释把第 1 条记录补到原长。Lua 语义安全。
PAD_COMMENT = "--"

OLD_ONCLICKUSE = """function CWndBattleFaceItem:OnClickUse()
\tlocal NetMsg = CUseBattleFace:new();
\tNetMsg.m_nIndex = self.m_nIndex;
\tNetMsg.m_nType = self.m_nKind;
\tNetMsg.m_bUsed = self:IsUsing( self.m_nIndex ) and 0 or 1;
\tg_App:SendShellMsg( NetMsg );
end"""

NEW_ONCLICKUSE = """function CWndBattleFaceItem:OnClickUse()
\tlocal NetMsg = CUseBattleFace:new();
\tNetMsg.m_nIndex = self.m_nIndex;
\tNetMsg.m_nType = self.m_nKind;
\tNetMsg.m_bUsed = self:IsUsing( self.m_nIndex ) and 0 or 1;
\tg_App:SendShellMsg( NetMsg );
\tlocal PlayerData = g_App:GetMainPlayerData().m_BattleFaceData;
\tfor i = 1, PlayerData:GetDataCount() do
\t\tlocal BattleFaceData = PlayerData:GetData( i - 1 );
\t\tif BattleFaceData:GetBattleFaceID() == self.m_nIndex then
\t\t\tBattleFaceData:SetUsed( NetMsg.m_bUsed );
\t\t\tbreak;
\t\tend
\tend
end"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("apk", help="最新 APK（re0_apks 里最后修改的包）")
    ap.add_argument("--entry", default=ENTRY)
    ap.add_argument("--out", default=str(ROOT / "build" / "ui_battleface_223a4a58.r"))
    args = ap.parse_args()

    data = zipfile.ZipFile(args.apk).read(args.entry)
    recs, end, problems = gf.parse_package(data)
    assert not problems and end == len(data) and len(recs) == 2, (len(recs), problems, end, len(data))
    l0, l1 = recs[0]["length"], recs[1]["length"]
    rec1 = recs[1]["data"]
    print(f"源 {args.apk}\n  {args.entry}\n  总长 {len(data)}  rec0 {l0}  rec1 {l1}")

    txt = recs[0]["data"].decode("utf-8").replace("\r\n", "\n")
    # 压缩：去头部注释 / 未使用的 eBattleFaceType 表 / 行尾空白 / 空行（语义等价，仅省字节）
    txt = re.sub(r"--region .*?\n--Date .*?\n--.*?\n", "", txt, count=1)
    txt = re.sub(r"local eBattleFaceType = \{[^}]*\}[ \t]*\n", "", txt)
    txt = "\n".join(x.rstrip() for x in txt.split("\n") if x.strip())
    assert OLD_ONCLICKUSE in txt, "找不到原始 OnClickUse（原包格式变了？）"
    txt = txt.replace(OLD_ONCLICKUSE, NEW_ONCLICKUSE)
    body = txt.encode("utf-8")
    if len(body) > l0:
        raise SystemExit(f"补丁后 {len(body)}B > 原记录 {l0}B，需要继续压缩")
    pad = l0 - len(body)
    assert pad >= 3, pad
    body = body + b"\n" + PAD_COMMENT.encode() + b"=" * (pad - 3)   # HACKHACK：等长填充
    assert len(body) == l0, (len(body), l0)

    out = gf.build_package([body, rec1])
    assert len(out) == len(data), (len(out), len(data))
    dst = pathlib.Path(args.out)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(out)
    OVERLAY.parent.mkdir(parents=True, exist_ok=True)
    OVERLAY.write_bytes(txt.encode("utf-8"))    # 仓库存未填充的紧凑源码
    print(f"OK  src {len(txt.encode('utf-8'))}B -> rec0 {l0}B  .r {len(out)}B (equal-length OK) -> {dst}")


if __name__ == "__main__":
    main()
