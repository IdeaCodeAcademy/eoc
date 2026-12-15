# EOC runtime စတင်အသုံးပြုနည်း

သီးသန့်စမ်းသပ်မယ့် project အသစ်နဲ့ local Docker ပါတဲ့ POSIX စက်ကို သုံးပါ။
`eoc runtime list` မှာပြထားတဲ့ image digest တွေကို အရင်ရယူပါ။
သက်ဆိုင်ရာ Odoo Community revision ရဲ့ archive ကို
`$SOURCES/<series>/community.tar.gz` နေရာမှာထားပြီး SHA-256 ကို စစ်ပါ။
Customer data နဲ့ production database လုံးဝမထည့်ပါနဲ့။

Odoo 16–18 အတွက် 19.0 image ထဲက Python environment ကို သုံးပြီး
သက်ဆိုင်ရာ version ရဲ့ source ကို သီးသန့် run ပါတယ်။
`eoc runtime list` က wheel ဖိုင်တွေကိုလည်း `$SOURCES/wheels/` ထဲ ထည့်ပါ။
16.0 အတွက် decorator 4.4.2 နဲ့ Werkzeug 2.0.2၊ 17.0 နဲ့ 18.0 အတွက်
decorator 5.1.1 လိုပါတယ်။

```sh
eoc runtime list
eoc runtime doctor --sources "$SOURCES"
eoc runtime validate --version 20.0 --sources "$SOURCES" --authorize-disposable
eoc runtime status
eoc runtime report --format html > matrix.html
eoc compatibility reconcile
eoc compatibility coverage
eoc platform doctor
```

Version အများအပြားအတွက် `--versions 16.0,17.0,18.0,19.0,20.0 --concurrency 1`
သုံးပါ။ Browser စမ်းသပ်ဖို့ `--browser` နဲ့ local browser adapter လိုပါတယ်။
အလုပ်ပြတ်သွားရင် မူလစမ်းသပ် project ထဲမှာ
`eoc runtime cleanup --run-id ID --authorize-disposable` သုံးပြီး သက်ဆိုင်ရာ
run ရဲ့ resource တွေကိုသာ ရှင်းပါ။ စမ်းသပ်ဒေတာကူးပြောင်းမှု အောင်မြင်ရုံနဲ့
database upgrade အပြည့်အစုံ အတည်ပြုလို့ မရပါ။

Managed installation နဲ့ project မှာ `qa` သို့မဟုတ် `full` profile ရွေးပါ။
Browser စမ်းမယ်ဆိုရင် Node.js၊ playwright-core နဲ့ Chrome သို့မဟုတ် Chromium
လိုပါတယ်။ လိုအပ်ရင် ယုံကြည်ရတဲ့ module directory ကို `NODE_PATH` မှာ ထည့်ပါ။
20.0 တစ်ခုတည်း စစ်တဲ့အခါ version အဟောင်းတွေက မှတ်တမ်းမရှိသေးရင်
ကူးပြောင်းမှု မစစ်နိုင်သေးလို့ `PARTIAL` ဖြစ်နိုင်ပါတယ်။
ဗားရှင်းအားလုံးကို `--browser` နဲ့ အစဉ်လိုက် စမ်းနိုင်ပါတယ်။
