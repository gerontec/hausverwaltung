#!/bin/bash
# Generate German Asterisk prompts (slin16) for the hv PIN bot with Piper on the dell CPU.
set -euo pipefail
OUT=/tmp/hvpin_sounds; rm -rf $OUT; mkdir -p $OUT
PIPER=~/python/venv_py311/bin/piper
MODEL=~/python/translator/piper_models/de_DE-thorsten-medium.onnx
say() {  # name text
  echo "$2" | $PIPER -m $MODEL -f $OUT/$1.wav --cuda false >/dev/null 2>&1 || echo "$2" | $PIPER -m $MODEL -f $OUT/$1.wav >/dev/null 2>&1
  sox $OUT/$1.wav -r 16000 -c 1 -b 16 -e signed-integer -t raw $OUT/$1.sln16 && rm $OUT/$1.wav
}
say hello  "Hallo. Hier ist der Zugang zur Hausverwaltung."
say user   "Ihr Benutzername lautet:"
say pin    "Ihre PIN lautet:"
say again  "Ich wiederhole."
say valid  "Die PIN gilt zehn Minuten und nur für eine Anmeldung. Auf Wiederhören."
say denied "Diese Rufnummer ist nicht freigeschaltet. Auf Wiederhören."
say error  "Der Dienst ist gerade nicht erreichbar. Bitte später noch einmal versuchen."
d=(null eins zwei drei vier fünf sechs sieben acht neun)
for i in $(seq 0 9); do say d$i "${d[$i]}."; done
declare -A L=([a]=A [b]=Be [c]=Ce [d]=De [e]=E [f]=Eff [g]=Ge [h]=Ha [i]=I [j]=Jot [k]=Ka [l]=Ell [m]=Emm [n]=Enn [o]=O [p]=Pe [q]=Ku [r]=Err [s]=Ess [t]=Te [u]=U [v]=Fau [w]=We [x]=Ix [y]=Ypsilon [z]=Zett)
for k in "${!L[@]}"; do say l$k "${L[$k]}."; done
say dot "Punkt." ; say dash "Minus." ; say under "Unterstrich."
ls $OUT | wc -l; du -sh $OUT
