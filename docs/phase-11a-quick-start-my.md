# Project တစ်ခုချင်းစီအတွက် Odoo ဗားရှင်းရွေးနည်း

EOC 0.1.0 ကို တစ်ကြိမ်တည်း ထည့်သွင်းပြီး project တစ်ခုချင်းစီအတွက်
သီးခြားသတ်မှတ်နိုင်ပါတယ်။ ယခင် Phase 10 မှာလည်း 0.1.0 သုံးထားလို့
အသစ်ထည့်မယ့် folder သီးခြားထားပါ။ ZIP ရဲ့ SHA-256 ကို အရင်စစ်ပါ။

```sh
APP="$HOME/.local/share/eoc-phase-11a"
./install.sh --install-root "$APP" --profile developer --non-interactive
export PATH="$APP/bin:$PATH"
eoc version
eoc versions validate
eoc versions support
```

`eoc version` က EOC ရဲ့ဗားရှင်းကို ပြပါတယ်။ `eoc versions detect` ကတော့
သင်ခွင့်ပြုထားတဲ့ project ထဲမှာ Odoo အတွက် ဘာအထောက်အထားတွေ ရှိလဲ စစ်ပါတယ်။
အောက်က ဥပမာမှာ project နှစ်ခုစလုံးရဲ့ `odoo` ထဲမှာ Community checkout ရှိပြီး
`custom-addons` ထဲမှာ ကိုယ်ပိုင် addon တွေရှိတယ်လို့ ယူဆထားပါတယ်။
မိမိလမ်းကြောင်းအမှန်တွေကို အစားထိုးသုံးပါ။

```sh
eoc versions detect --project ./team19
eoc versions detect --project ./team16
```

`CONFLICT` ဖြစ်ရင် release ဖိုင်၊ Git branch၊ Docker image နဲ့ project
သတ်မှတ်ချက်တွေကို အရင်တိုက်စစ်ပါ။ `UNKNOWN` ဆိုရင် addon ရဲ့ version တစ်ခုတည်းကို
ကြည့်ပြီး Odoo ဗားရှင်း မဆုံးဖြတ်ပါနဲ့။ သက်ဆိုင်ရာ series ကို အတည်ပြုပြီးမှ
အောက်ပါအတိုင်း ဆက်လုပ်ပါ။

```sh
eoc init --project ./team19 --odoo-version 19.0 --edition community \
  --community odoo --custom-addons custom-addons --non-interactive
eoc init --project ./team16 --odoo-version 16.0 --edition community \
  --community odoo --custom-addons custom-addons --non-interactive
eoc scan --project ./team19
eoc scan --project ./team16
eoc compatibility report --project ./team19 --format json
eoc compatibility explain security.access.19
eoc context build --project ./team16 --task backend \
  --query "ကုမ္ပဏီအလိုက် ပိုင်ဆိုင်မှုစာရင်း ဖန်တီးပါ" \
  --include-source --include-skills --include-memory --budget 8000
```

`.eoc` ကို project တစ်ခုကနေ တစ်ခု မကူးပါနဲ့။ `VERIFIED_COMPATIBILITY`
ဆိုတာ စစ်ထားတဲ့ declaration တွေအတွက်ပဲ အတည်ပြုပါတယ်။ အသုံးပြုသူရဲ့
လက်တွေ့လုပ်ပိုင်ခွင့်၊ Odoo installation၊ upgrade နဲ့ Enterprise လိုင်စင်ကို
သီးခြားစစ်ဆေးဖို့ လိုပါတယ်။
