#!/bin/bash
# Generate German Asterisk prompts (slin16) for the hv PIN bot with Piper on the dell CPU.
# thorsten-high, a bit slower and with less generator noise; highpass + normalise to -3 dBFS
# (no clipping) and silence around every item so digits/letters do not run together.
set -euo pipefail
DOOR=${DOOR_NAME:-die Haustür}   # spoken name of the door (real address only on the dell, not in git)
OUT=/tmp/hvpin_sounds; rm -rf $OUT; mkdir -p $OUT
PIPER=~/python/venv_py311/bin/piper
MODEL=~/python/translator/piper_models/de_DE-thorsten-high.onnx
say() {  # name text pad_before pad_after length_scale; ONLY="a b" renders just those
  [[ -n "${ONLY:-}" && " $ONLY " != *" $1 "* ]] && return 0
  echo "$2" | $PIPER -m $MODEL -f $OUT/$1.wav --length-scale "${5:-1.12}" --noise-scale 0.45 --noise-w 0.6 >/dev/null 2>&1
  sox -V1 $OUT/$1.wav -r 16000 -c 1 -b 16 -e signed-integer -t raw $OUT/$1.sln16 \
      highpass 80 silence 1 0.01 0.05% reverse silence 1 0.01 0.05% reverse norm -3 pad "$3" "$4"
  rm $OUT/$1.wav
}
say hello  "Hallo. Hier ist der Zugang zur Hausverwaltung."          0.2 0.3
say user   "Ihr Benutzername lautet:"                               0.0 0.3
say pin    "Ihre Pin lautet:"                                       0.3 0.5
say again  "Ich wiederhole."                                        0.5 0.3
say valid  "Die Pin gilt zehn Minuten und nur für eine Anmeldung. Auf Wiederhören." 0.5 0.5
say denied "Diese Rufnummer ist noch nicht freigeschaltet. Wenn Sie Zugang zur Hausverwaltung möchten, nennen Sie nach dem Signalton Ihren Namen und Ihre E-Mail-Adresse. Legen Sie danach einfach auf." 0.3 0.4
say reqthanks "Vielen Dank. Ihre Anfrage wird geprüft. Auf Wiederhören." 0.5 0.5
say doorhint "Wähle Neun, um $DOOR zu öffnen."                 0.3 0.4
say dooropen "$DOOR ist offen. Auf Wiederhören."             0.3 0.5
say doorfail "$DOOR konnte nicht geöffnet werden."          0.3 0.5
say error  "Der Dienst ist gerade nicht erreichbar. Bitte später noch einmal versuchen." 0.3 0.5
d=(Null Eins Zwo Drei Vier Fünf Sechs Sieben Acht Neun)
for i in $(seq 0 9); do say d$i "${d[$i]}." 0.1 0.55 1.2; done
declare -A L=([a]=A [b]=Be [c]=Ce [d]=De [e]=E [f]=Eff [g]=Ge [h]=Ha [i]=I [j]=Jot [k]=Ka [l]=Ell [m]=Emm [n]=Enn [o]=O [p]=Pe [q]=Ku [r]=Err [s]=Ess [t]=Te [u]=U [v]=Fau [w]=We [x]=Ix [y]=Ypsilon [z]=Zett)
# German spelling alphabet (user: "a wie Anton, b wie Berta")
declare -A W=([a]=Anton [b]=Berta [c]=Cäsar [d]=Dora [e]=Emil [f]=Friedrich [g]=Gustav [h]=Heinrich [i]=Ida [j]=Julius [k]=Kaufmann [l]=Ludwig [m]=Martha [n]=Nordpol [o]=Otto [p]=Paula [q]=Quelle [r]=Richard [s]=Samuel [t]=Theodor [u]=Ulrich [v]=Viktor [w]=Wilhelm [x]=Xanthippe [y]=Ypsilon [z]=Zacharias)
for k in "${!L[@]}"; do say l$k "${L[$k]} wie ${W[$k]}." 0.1 0.5; done
# two-digit groups n00..n99 for PINs read in pairs ("einundachtzig fünfundzwanzig", "null fünf")
while IFS='|' read -r name text; do say "$name" "$text" 0.1 0.6 1.1; done < <(python3 - <<'PY'
ones = "null eins zwei drei vier fünf sechs sieben acht neun".split()
teens = "zehn elf zwölf dreizehn vierzehn fünfzehn sechzehn siebzehn achtzehn neunzehn".split()
tens = {2: "zwanzig", 3: "dreißig", 4: "vierzig", 5: "fünfzig", 6: "sechzig", 7: "siebzig", 8: "achtzig", 9: "neunzig"}
for n in range(100):
    t, o = divmod(n, 10)
    if t == 0:
        w = f"null {ones[o]}"
    elif t == 1:
        w = teens[o]
    elif o == 0:
        w = tens[t]
    else:
        w = ("ein" if o == 1 else ones[o]) + "und" + tens[t]
    print(f"n{n:02d}|{w.capitalize()}.")
PY
)
# call counter for whitelisted callers (user 2026-12-09: female voice "callcount now 2" from the 2nd call in 30 min)
MODEL_EN=~/python/translator/piper_models/en_US-amy-medium.onnx
say_en() {  # name text: English female voice, same post-processing
  [[ -n "${ONLY:-}" && " $ONLY " != *" $1 "* ]] && return 0
  echo "$2" | $PIPER -m $MODEL_EN -f $OUT/$1.wav --length-scale 1.05 --noise-scale 0.45 --noise-w 0.6 >/dev/null 2>&1
  sox -V1 $OUT/$1.wav -r 16000 -c 1 -b 16 -e signed-integer -t raw $OUT/$1.sln16 \
      highpass 80 silence 1 0.01 0.05% reverse silence 1 0.01 0.05% reverse norm -3 pad 0.2 0.4
  rm $OUT/$1.wav
}
for i in $(seq 2 30); do say_en cc$i "Call count now $i."; done
say_en ccmany "Call count now more than thirty."
say dot "Punkt." 0.1 0.5 ; say dash "Minus." 0.1 0.5 ; say under "Unterstrich." 0.1 0.5
ls $OUT | wc -l; du -sh $OUT
