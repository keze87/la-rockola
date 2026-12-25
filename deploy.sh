#!/usr/bin/env bash
# ============================================================================
# Qué hace: Compila el APK release de La Rockola (arm64 o x86_64, solo si hubo
#           cambios o con --force) y después pregunta en qué dispositivo(s)
#           instalar por ADB (USB o TCP).
# Cómo se usa: ./deploy.sh [--force | -f] [--flavor arm64|x86_64]
# ============================================================================
set -euo pipefail

FLAVOR="arm64"
FORCE_BUILD=0

while (( $# > 0 )); do
  case "$1" in
    -f|--force)
      FORCE_BUILD=1
      shift
      ;;
    --flavor)
      if [[ $# -lt 2 ]]; then
        echo "Error: --flavor requiere un valor (arm64 o x86_64)."
        exit 1
      fi
      FLAVOR="$2"
      shift 2
      ;;
    --flavor=*)
      FLAVOR="${1#*=}"
      shift
      ;;
    -h|--help)
      echo "Uso: ./deploy.sh [--force | -f] [--flavor arm64|x86_64]"
      echo "  -f, --force       Fuerza la recompilación del APK release aunque no haya cambios."
      echo "  --flavor FLAVOR   Arquitectura a compilar/instalar (por defecto: arm64)."
      exit 0
      ;;
    *)
      echo "Opción desconocida: $1 (usá --help para ver las opciones)."
      exit 1
      ;;
  esac
done

if [[ "$FLAVOR" != "arm64" && "$FLAVOR" != "x86_64" ]]; then
  echo "Error: Flavor inválido '$FLAVOR' (usá arm64 o x86_64)."
  exit 1
fi

APK_PATH="android/app/build/outputs/apk/${FLAVOR}/release/app-${FLAVOR}-release.apk"

if ! command -v adb >/dev/null 2>&1; then
  echo "Error: 'adb' no está instalado o no se encuentra en el PATH."
  exit 1
fi

needs_rebuild() {
  [[ "$FORCE_BUILD" -eq 1 ]] && return 0
  [[ ! -f "$APK_PATH" ]] && return 0

  local inputs=(
    src
    app
    package.json
    vite.config.ts
    capacitor.config.ts
    scripts/build_android.py
    android/build.gradle
    android/settings.gradle
    android/variables.gradle
    android/gradle.properties
    android/app/build.gradle
    android/app/proguard-rules.pro
    android/app/src/main/AndroidManifest.xml
    android/app/src/main/java
    android/app/src/main/res
  )
  [[ -f android/keystore.properties ]] && inputs+=(android/keystore.properties)

  local existing=()
  for path in "${inputs[@]}"; do
    [[ -e "$path" ]] && existing+=("$path")
  done

  [[ -n "$(find "${existing[@]}" -type f -newer "$APK_PATH" -not -path "*/__pycache__/*" -print -quit)" ]]
}

if needs_rebuild; then
  echo "==> Compilando La Rockola Android (${FLAVOR}, Release)..."
  python3 scripts/build_android.py --flavor "$FLAVOR" --release
else
  echo "==> Sin cambios desde el último build; reutilizando $APK_PATH (usá --force para recompilar)."
fi

if [[ ! -f "$APK_PATH" ]]; then
  echo "Error: No se encontró el APK en $APK_PATH"
  exit 1
fi

SERIALS=()
DEVICE_LABELS=()

while IFS= read -r line; do
  [[ -z "$line" || "$line" == "List of devices attached"* ]] && continue

  serial=$(awk '{print $1}' <<< "$line")
  state=$(awk '{print $2}' <<< "$line")

  if [[ "$state" == "device" ]]; then
    model=$(grep -oE 'model:[^ ]+' <<< "$line" | cut -d: -f2 || true)
    if [[ "$serial" == *:* ]]; then
      tipo="TCP"
    else
      tipo="USB"
    fi
    SERIALS+=("$serial")
    DEVICE_LABELS+=("[$tipo] $serial${model:+ ($model)}")
  fi
done < <(adb devices -l)

TARGETS=()
LABELS=()

if (( ${#SERIALS[@]} > 0 )); then
  LABELS+=("Todos los dispositivos conectados (${#SERIALS[@]}) [por defecto]")
  LABELS+=("${DEVICE_LABELS[@]}")
fi

LABELS+=("Conectar nuevo dispositivo por TCP...")
LABELS+=("Salir")

echo "Seleccioná el dispositivo destino (Enter para instalar en todos):"
for i in "${!LABELS[@]}"; do
  echo "$((i + 1))) ${LABELS[$i]}"
done

while true; do
  read -rp "Opción [1]: " reply
  reply="${reply:-1}"

  if ! [[ "$reply" =~ ^[0-9]+$ ]]; then
    echo "Opción inválida, intentá de nuevo."
    continue
  fi

  idx=$((reply - 1))
  if (( idx < 0 || idx >= ${#LABELS[@]} )); then
    echo "Opción inválida, intentá de nuevo."
    continue
  fi

  opt="${LABELS[$idx]}"
  if [[ "$opt" == "Salir" ]]; then
    exit 0
  elif [[ "$opt" == "Conectar nuevo dispositivo por TCP..." ]]; then
    read -rp "Ingresá IP[:PUERTO] (ej. 192.168.1.50 o 192.168.1.50:41235): " input_addr
    [[ -z "$input_addr" ]] && { echo "Dirección vacía."; exit 1; }
    [[ "$input_addr" != *:* ]] && input_addr="${input_addr}:5555"

    echo "==> Conectando a $input_addr..."
    adb connect "$input_addr"

    if ! adb devices | grep -qE "^${input_addr}[[:space:]]+device$"; then
      echo "Error: No se pudo conectar a $input_addr."
      exit 1
    fi
    TARGETS=("$input_addr")
    break
  elif (( ${#SERIALS[@]} > 0 && idx == 0 )); then
    TARGETS=("${SERIALS[@]}")
    break
  else
    serial_idx=$(( ${#SERIALS[@]} > 0 ? idx - 1 : idx ))
    TARGETS=("${SERIALS[$serial_idx]}")
    break
  fi
done

echo "==> Destinos seleccionados: ${TARGETS[*]}"
for target in "${TARGETS[@]}"; do
  echo "==> Instalando $APK_PATH en $target..."
  adb -s "$target" install -r "$APK_PATH"
done

echo "==> ¡Instalación completada!"
