#!/usr/bin/env python3
"""
App Studio Self-Healing Android Auto-Fixer
Runs both before compilation (--precheck) and after any failed Gradle attempt (--log <file>).
Automatically reads compiler errors, patches Kotlin/XML/Gradle/Manifest files, and reports fixes.
"""
import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(".")

COMPOSE_IMPORTS = {
    "@Composable": "androidx.compose.runtime.Composable",
    "RoundedCornerShape": "androidx.compose.foundation.shape.RoundedCornerShape",
    "Modifier.": "androidx.compose.ui.Modifier",
    "remember {": "androidx.compose.runtime.remember",
    "mutableStateListOf": "androidx.compose.runtime.mutableStateListOf",
    "mutableIntStateOf": "androidx.compose.runtime.mutableIntStateOf",
    "Spacer": "androidx.compose.foundation.layout.Spacer",
    "height(": "androidx.compose.foundation.layout.height",
    "width(": "androidx.compose.foundation.layout.width",
    "padding(": "androidx.compose.foundation.layout.padding",
    "Arrangement": "androidx.compose.foundation.layout.Arrangement",
    "Alignment": "androidx.compose.ui.Alignment",
    "FontWeight": "androidx.compose.ui.text.font.FontWeight",
    "Color(": "androidx.compose.ui.graphics.Color",
    ".dp": "androidx.compose.ui.unit.dp",
    ".sp": "androidx.compose.ui.unit.sp",
}


def add_import(content: str, fqn: str) -> tuple[str, bool]:
    if f"import {fqn}" in content:
        return content, False
    match = re.search(r"^package\s+[^\n]+\n", content, flags=re.M)
    if not match:
        return content, False
    insert_at = match.end()
    return content[:insert_at] + f"\nimport {fqn}\n" + content[insert_at:], True


def precheck() -> list[str]:
    fixes = []
    manifest_path = ROOT / "app/src/main/AndroidManifest.xml"
    if manifest_path.exists():
        m = manifest_path.read_text(encoding="utf-8")
        if not m.startswith("<?xml"):
            m = '<?xml version="1.0" encoding="utf-8"?>\n' + m
            fixes.append("Added XML header to AndroidManifest.xml")
        if 'android:exported="true"' not in m and 'android:name=".MainActivity"' in m:
            m = m.replace(
                'android:name=".MainActivity"',
                'android:name=".MainActivity"\n            android:exported="true"',
            )
            fixes.append("Added android:exported=true to MainActivity")
        manifest_path.write_text(m, encoding="utf-8")

    app_gradle = ROOT / "app/build.gradle.kts"
    if app_gradle.exists():
        g = app_gradle.read_text(encoding="utf-8")
        if re.search(r"compileSdk\s*=\s*(31|32|33)\b", g):
            g = re.sub(r"compileSdk\s*=\s*\d+", "compileSdk = 35", g)
            g = re.sub(r"targetSdk\s*=\s*\d+", "targetSdk = 35", g)
            app_gradle.write_text(g, encoding="utf-8")
            fixes.append("Upgraded compileSdk/targetSdk to 35")

    for kt in ROOT.rglob("*.kt"):
        src = kt.read_text(encoding="utf-8")
        orig = src
        for token, fqn in COMPOSE_IMPORTS.items():
            if token in src and f"import {fqn}" not in src:
                if fqn.endswith(".dp") and "unit.dp" in src:
                    continue
                src, changed = add_import(src, fqn)
                if changed:
                    fixes.append(f"Auto-imported {fqn} in {kt}")

        opens = src.count("{")
        closes = src.count("}")
        if opens > closes:
            src += "\n" + ("}" * (opens - closes)) + "\n"
            fixes.append(f"Balanced {opens - closes} unclosed brace(s) in {kt}")

        if src != orig:
            kt.write_text(src, encoding="utf-8")

    return fixes


def fix_from_log(log_text: str) -> list[str]:
    fixes = []

    # 1. Heap / OOM fix
    if re.search(r"OutOfMemoryError|Java heap space|GC overhead", log_text, re.I):
        gp = ROOT / "gradle.properties"
        if gp.exists():
            txt = gp.read_text(encoding="utf-8")
            txt2 = re.sub(r"-Xmx\d+m", "-Xmx4096m", txt)
            if txt2 == txt and "org.gradle.jvmargs" not in txt:
                txt2 += "\norg.gradle.jvmargs=-Xmx4096m -Dfile.encoding=UTF-8\n"
            gp.write_text(txt2, encoding="utf-8")
            fixes.append("Increased Gradle JVM heap to 4096 MB")

    # 2. Missing OptIn for ExperimentalMaterial3Api
    if "ExperimentalMaterial3Api" in log_text:
        for kt in ROOT.rglob("*.kt"):
            txt = kt.read_text(encoding="utf-8")
            if "TopAppBar(" in txt and "@OptIn(ExperimentalMaterial3Api::class)" not in txt:
                txt, _ = add_import(txt, "androidx.compose.material3.ExperimentalMaterial3Api")
                txt = txt.replace("@Composable\nfun AppStudioRoot", "@OptIn(ExperimentalMaterial3Api::class)\n@Composable\nfun AppStudioRoot")
                kt.write_text(txt, encoding="utf-8")
                fixes.append(f"Added @OptIn(ExperimentalMaterial3Api::class) in {kt}")

    # 3. Unresolved reference auto-imports
    for match in re.finditer(r"Unresolved reference:?\s*([A-Za-z_][A-Za-z0-9_]*)", log_text):
        sym = match.group(1)
        for token, fqn in COMPOSE_IMPORTS.items():
            if fqn.endswith(f".{sym}"):
                for kt in ROOT.rglob("*.kt"):
                    txt = kt.read_text(encoding="utf-8")
                    if sym in txt and f"import {fqn}" not in txt:
                        txt, changed = add_import(txt, fqn)
                        if changed:
                            kt.write_text(txt, encoding="utf-8")
                            fixes.append(f"Resolved {sym} by importing {fqn} in {kt}")

    # 4. Run precheck as safety net
    fixes.extend(precheck())
    return fixes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--precheck", action="store_true")
    parser.add_argument("--log", type=str, default="")
    args = parser.parse_args()

    fixes = []
    if args.precheck:
        fixes.extend(precheck())
    if args.log:
        lp = pathlib.Path(args.log)
        if lp.exists():
            fixes.extend(fix_from_log(lp.read_text(encoding="utf-8", errors="ignore")))

    if fixes:
        print(f"Applied {len(fixes)} self-healing fix(es):")
        for f in fixes:
            print(f"  - {f}")
    else:
        print("No fixes needed.")


if __name__ == "__main__":
    main()
