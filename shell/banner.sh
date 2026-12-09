#!/usr/bin/env bash
# Big Shell node access banner. Shown once per login shell (SSH or the monitor).
e=$'\e[' N="${e}0m" C8="${e}90m" C7="${e}37m" C15="${e}97m" C2="${e}32m" C10="${e}92m" C9="${e}91m" C11="${e}93m" U="${e}4m"
LM="${e}92m"
h="─" mk="■" rl="│" tl="┬" ml="┼" bl="┴" bar="▮"
[ "$TERM" = linux ] && { h="-"; mk="#"; rl="|"; tl="+"; ml="+"; bl="+"; bar="="; }
W=${COLUMNS:-$(tput cols 2>/dev/null || echo 80)}; [ "$W" -gt 76 ] && W=76; [ "$W" -lt 50 ] && W=50
rule() { local s; printf -v s '%*s' "$((W-3))" ''; printf '%s%s%s%s%s%s\n' "$C8" "$h$h" "$1" "${s// /$h}" "$N"; }
row()  { printf '%s  %s%s %s%-10s%s %s%s\n' "$C8" "${3:-$rl}" "$N" "$LM" "$1" "$N" "$2" "$N"; }

host=${HOSTNAME%%.*}; user=${USER:-$(id -un)}
if [ -n "$SSH_CONNECTION" ]; then via="ssh from ${SSH_CONNECTION%% *}"; else via="console $(tty 2>/dev/null | sed 's#/dev/##')"; fi

# CORE
up=$(uptime -p 2>/dev/null | sed 's/^up //;s/ days\?/d/;s/ hours\?/h/;s/ minutes\?/m/g;s/,//g')
read -r l1 _ < /proc/loadavg
mem=$(free -b | awk '/^Mem:/{printf "%.1f/%.1fG", $3/2^30, $2/2^30}')
t=""; for d in /sys/class/hwmon/hwmon*; do [ "$(cat "$d/name" 2>/dev/null)" = coretemp ] && t=$(( $(cat "$d/temp1_input") / 1000 ))°C && break; done
[ -z "$t" ] && [ -r /sys/class/thermal/thermal_zone0/temp ] && t=$(( $(cat /sys/class/thermal/thermal_zone0/temp) / 1000 ))°C
core="up ${up:-?}  ${C8}·${N} load $l1  ${C8}·${N} mem $mem${t:+  ${C8}·${N} $t}"

# STRUT A: network
lan=$(ip -4 -o addr show scope global 2>/dev/null | awk '$2!~/^tailscale/{print $4; exit}' | cut -d/ -f1)
ts=$(command -v tailscale >/dev/null && timeout 1 tailscale ip -4 2>/dev/null | head -1)
neta="lan ${lan:-none}${ts:+  ${C8}·${N} tailnet $ts}"

# STRUT D: storage
if command -v zpool >/dev/null && [ -n "$(zpool list -H -o name 2>/dev/null)" ]; then
  read -r pn ph pa ps <<<"$(zpool list -H -o name,health,alloc,size | head -1)"
  [ "$ph" = ONLINE ] && hc=$C10 || hc=$C9
  stor="$pn ${hc}${ph,,}${N}  ${C8}·${N} $pa/$ps"
  ek=$(zfs get -H -o value keystatus "${BS_ESTHAR:-$pn/esthar}" 2>/dev/null)
  [ "$ek" = unavailable ] && stor="$stor  ${C8}·${N} ${C11}esthar locked${N} ${C8}(esthar unlock)${N}"
else
  stor="${C8}no pool yet${N}  ${C8}·${N} system disk $(df -h --output=pcent,size / | tail -1 | awk '{print $1" of "$2}')"
fi

# Updates
upd=""
if [ -r /var/lib/update-notifier/updates-available ]; then
  n=$(grep -oE '^[0-9]+ (updates|update) can be applied' /var/lib/update-notifier/updates-available | grep -oE '^[0-9]+')
  [ "${n:-0}" -gt 0 ] && upd="${C11}$n pending${N}"
fi
[ -f /var/run/reboot-required ] && upd="${upd:+$upd  ${C8}·${N} }${C11}reboot required${N}"

# Phase (from the prompt)
ph=""; declare -F __bs_phase >/dev/null && ph=$(__bs_phase)
case $ph in CAUTION) pb="${e}30;103m CAUTION $N";; EVASION) pb="${e}30;105m EVASION $N";; ALERT) pb="${e}97;41m ALERT $N";; *) pb="";; esac

# Draw
title="NODE ACCESS/${host^^}"
echo
rule "$tl"
pad=$(( W - 8 - ${#title} )); [ -n "$pb" ] && pad=$(( pad - ${#ph} - 3 ))
printf '%s  %s %s%s%s%s%*s%s%s%s%s\n' "$C8" "$rl" "$C15" "$U" "$title" "$N" "$pad" '' "${pb:+$pb }" "$C8" "100%" "$N"
rule "$ml"
printf '%s  %s%s %s%-10s%s %s%s%s  %s·%s %s%s%s\n' "$C10" "$mk" "$N" "$C15" "OPERATOR" "$N" "$C15" "${user^^}" "$N" "$C8" "$N" "$C7" "$via" "$N"
# area data bar, animated briefly on a real terminal
bw=$(( W - 26 )); [ "$bw" -gt 30 ] && bw=30
printf '%s  %s%s %s%-10s%s ' "$C8" "$rl" "$N" "$C8" "AREA DATA" "$N"
if [ -t 1 ] && [ -z "$BS_NO_ANIM" ]; then for ((i=0;i<bw;i++)); do printf '%s%s%s' "$C7" "$bar" "$N"; sleep 0.012; done
else printf -v b '%*s' "$bw" ''; printf '%s%s%s' "$C7" "${b// /$bar}" "$N"; fi
printf ' %sloaded%s\n' "$C2" "$N"
printf '%s  %s%s\n' "$C8" "$rl" "$N"
row "SYSTEM"    "$C7$core"
row "NETWORK" "$C7$neta"
row "STORAGE" "$C7$stor"
[ -n "$upd" ] && row "UPDATES" "$upd"
rule "$bl"
hint=""; command -v bigshell >/dev/null && hint="status = full board  · desk = desktop  · manual = how-to  · bigshell = all"
[ -n "$hint" ] && printf '     %s%s%s\n' "$C8" "$hint" "$N"
echo
