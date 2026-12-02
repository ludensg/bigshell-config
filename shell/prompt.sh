# Big Shell node prompt v2 (sourced from ~/.bashrc). Colours come from the terminal's 16-colour scheme.
case $- in *i*) ;; *) return;; esac
__bs_phase() {  # prints CAUTION / EVASION / ALERT, or nothing when all is well
  local r=0 use f
  [ -f /var/run/reboot-required ] && r=1
  use=$(df --output=pcent / 2>/dev/null | tail -1 | tr -dc 0-9); [ "${use:-0}" -ge 85 ] && r=1
  if [ -r "$HOME/.cache/bigshell/phase" ]; then read -r f < "$HOME/.cache/bigshell/phase"
    case $f in CAUTION) [ $r -lt 1 ] && r=1;; EVASION) [ $r -lt 2 ] && r=2;; ALERT) r=3;; esac; fi
  [ "$(systemctl is-system-running 2>/dev/null)" = degraded ] && r=3
  case $r in 1) echo CAUTION;; 2) echo EVASION;; 3) echo ALERT;; esac
}
__bs_prompt() {
  local st=$? e='\[\e[' 
  local N="${e}0m\]" C8="${e}90m\]" C15="${e}97m\]" C2="${e}32m\]" C10="${e}92m\]" C7="${e}37m\]" C9="${e}91m\]" U="${e}4m\]"
  local rail="┃" mk="■" ar="▸" dot="▪" h="─" x="✕"
  [ "$TERM" = linux ] && { rail="|"; mk="#"; ar=">"; dot="*"; h="-"; x="x"; }
  local host=${HOSTNAME%%.*} title link=SSH t ph phs="" phl=0 who=$C15
  title="${host^^}/${USER^^}"; [ -z "$SSH_CONNECTION" ] && link=LOCAL
  [ "$EUID" -eq 0 ] && who=$C9
  printf -v t '%(%H:%M:%S)T' -1
  ph=$(__bs_phase)
  case $ph in
    CAUTION) phs="${e}30;103m\] CAUTION ${N}${C8}${h}${h} "; phl=12;;
    EVASION) phs="${e}30;105m\] EVASION ${N}${C8}${h}${h} "; phl=12;;
    ALERT)   phs="${e}97;41m\] ALERT ${N}${C8}${h}${h} ";   phl=10;;
  esac
  local cols=${COLUMNS:-80} n line
  n=$(( cols - 2 - ${#title} - 2 - phl - ${#link} - 3 - ${#t} - 1 )); [ $n -lt 3 ] && n=3
  printf -v line '%*s' "$n" ''; line=${line// /$h}
  local mark="${C10}${mk}" tail="${C2}${ar}"
  [ $st -ne 0 ] && { mark="${C9}${mk}"; tail="${C9}${x}${st} ${ar}"; }
  PS1="${C8}${rail} ${who}${U}${title}${N} ${C8}${line} ${phs}${C2}${link}${C8} ${dot} ${C7}${t}${N}\n${mark} ${C15}\w ${tail}${N} "
}
shopt -s checkwinsize
PROMPT_COMMAND=__bs_prompt
export LS_COLORS='di=92:ln=96:ex=33:or=91:mi=91:*.zst=35:*.gz=35:*.tar=35:*.zip=35:*.7z=35'
alias ls='ls --color=auto' grep='grep --color=auto'
