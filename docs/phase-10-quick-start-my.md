# EOC ကို စတင်အသုံးပြုနည်း

ငါးမိနစ်အတွင်း စတင်နိုင်ဖို့ ရည်မှန်းထားပါတယ်။ ကြာချိန်က စက်နဲ့ project အရွယ်အစားအပေါ် မူတည်ပါတယ်။ macOS သို့မဟုတ် Linux မှာ Python 3.11 နှင့်အထက်၊ venv နဲ့ ensurepip လိုအပ်ပါတယ်။ ZIP ရဲ့ SHA-256 ကို သီးခြားရရှိထားတဲ့ checksum နဲ့ တိုက်စစ်ပါ။ ဒီ local release မှာ ဒစ်ဂျစ်တယ်လက်မှတ် မပါဝင်ပါဘူး။

## စမ်းသပ်တပ်ဆင်ခြင်း

Portable bundle ကို ဖြည်ပြီး အဲဒီ directory ထဲမှာ အောက်ပါအတိုင်း လုပ်ဆောင်ပါ။ APP အတွက် အရင်က အသုံးမပြုထားတဲ့ နေရာကို ရွေးပါ။ PATH ကို လက်ရှိ terminal မှာပဲ ပြောင်းထားပါတယ်။

```sh
APP="$HOME/.local/share/eoc-demo"
PROJECT="$(mktemp -d)"
./install.sh --install-root "$APP" --profile developer --dry-run
./install.sh --install-root "$APP" --profile developer --non-interactive
export PATH="$APP/bin:$PATH"
eoc version
eoc doctor --offline --json
eoc init --project "$PROJECT" --dry-run
eoc init --project "$PROJECT" --non-interactive
eoc status --project "$PROJECT"
eoc knowledge search "purchase approval"
eoc workflows plan "Review purchase approval" --project "$PROJECT"
```

မိမိခွင့်ပြုထားတဲ့ Odoo project ရှိပြီးသားဆိုရင် `PROJECT` ကို အဲဒီ directory အဖြစ် သတ်မှတ်ပါ။ `eoc setup --project "$PROJECT" --language my --interactive` နဲ့ ရွေးချယ်စရာတွေကို ကြည့်နိုင်ပါတယ်။ သိမ်းမယ့်ဖိုင်တွေကို အရင်စစ်ပြီးမှ အတည်ပြုပါ။

```sh
eoc source detect --project "$PROJECT"
eoc scan --project "$PROJECT"
eoc discover "purchase approval" --project "$PROJECT"
```

Source တည်နေရာ မှန်ကန်မှ scan လုပ်ပါ။ လက်ရှိ Odoo database ထဲက setting ကို ဒီစမ်းသပ်မှုနဲ့ အတည်မပြုနိုင်ပါဘူး။

MCP ပါသုံးချင်ရင် စက်နဲ့ကိုက်ညီတဲ့ dependency wheels တွေ ရရှိထားပြီးမှ သီးခြားနေရာမှာ `--profile full --wheelhouse "$WHEELS"` နဲ့ တပ်ဆင်ပါ။ `eoc mcp test --transport stdio` နဲ့ စစ်ပါ။ ChatGPT ကို ကိုယ်တိုင်ထည့်သုံးဖို့ `eoc export chatgpt --profile developer --output "$PROJECT/starter.zip"` သုံးနိုင်ပါတယ်။

Project ချိတ်ဆက်မှု ဖြုတ်မယ်ဆိုရင် `eoc project detach --project "$PROJECT" --dry-run` ကို အရင်ကြည့်ပါ။ တပ်ဆင်ထားတဲ့ application ကို ဖယ်ရှားမယ်ဆိုရင် `eoc uninstall --dry-run` နဲ့ စစ်ပါ။ Windows မှာ တပ်ဆင်အသုံးပြုနိုင်မှုကို အတည်မပြုရသေးပါဘူး။
