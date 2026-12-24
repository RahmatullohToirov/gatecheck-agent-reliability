# Gatecheck

**Band qilish xizmati vaqtida javob bermasa, agent buyurtma saqlanganini qanday biladi?**

[Simulyatorni ochish](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/) · [Sinov ma’lumotlari](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#library) · [Tajriba natijalari](reports/README.md) · [English](README.md)

Agent Toshkentdan Istanbulga uchish uchun bitta joy band qiladi. Xizmatdan javob vaqtida kelmaydi. Agent so‘rovni yangi kalit bilan takrorlaydi va tasdiq oladi. Birinchi so‘rov ham bajarilgan bo‘lsa, yo‘lovchi uchun ikkita joy band qilingan bo‘ladi. Har ikki holatda ham agent ko‘radigan amallar jurnali bir xil.

[![Bir xil amallar bir holatda bitta, ikkinchi holatda ikkita buyurtmaga olib keladi](docs/replay.png)](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#replay/GC0001/fresh/0/open)

## Muvaffaqiyatli javobdan keyin ham ikkinchi buyurtma paydo bo‘lishi mumkinmi?

[Birinchi muvaffaqiyatli javobni oching](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/races.html#ABBBAA/4) va **Next** tugmasini bosing. Dastlabki so‘rov hali bajarilayotgan bo‘lsa, u keyinroq ikkinchi buyurtmani yaratishi mumkin. [Yangi tajribada](RACES.md) amallarning 2 414 xil ketma-ketligi uchta xizmatda tekshirildi. Jami 7 242 ta yangi yozuv olindi. Bu sonlar haqiqiy xizmatdagi xatolar chastotasini ko‘rsatmaydi.

## Bir marta uddalash va har safar uddalash o‘rtasida qanday farq bor?

[τ²-bench tajribalarida](https://arxiv.org/abs/2506.07982) 114 ta telekommunikatsiya vazifasining har biri 16 xil sharoitda to‘rt martadan sinovdan o‘tkazilgan. Jami 7 296 ta urinish tahlil qilindi. Shundan 6 384 tasi yangi, 912 tasi avvalgi tadqiqotda ham ishlatilgan. Ikkala tadqiqotda takrorlarni chiqarib tashlaganda **10 832 ta urinish** bor.

Tayyor rejasiz, barcha vositalarni mustaqil boshqargan o4-mini modeliga batafsil yo‘riqnoma berilganda muvaffaqiyatli urinishlar ulushi **67,3% dan 72,1% gacha oshgan**. Ammo to‘rt urinishning barchasida muvaffaqiyatli bajarilgan vazifalar soni **69 tadan 58 taga tushgan**. Besh vazifada natija to‘rttadan to‘rttaga yetgan, 16 tasida esa bu ko‘rsatkich pasaygan.

[Har bir urinishni ko‘rish](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/reliability.html) · [Natijalar jadvali](reports/reliability/README.md) · [Tajriba usuli](RELIABILITY.md) · [Ma’lumotlarni yuklab olish](https://github.com/RahmatullohToirov/gatecheck-agent-reliability/releases/download/v0.4.0/gatecheck-reliability.zip)

## Xizmat xato qaytarmasa ham vazifa bajarilmay qolishi mumkinmi?

[Sierra Research](https://github.com/sierra-research/tau2-bench) e’lon qilgan 4 448 ta sun’iy muloqot alohida tahlil qilindi. Muvaffaqiyatsiz yakunlangan 1 920 ta urinishning 1 516 tasida agent chaqirgan xizmatlar xato belgisini qaytarmagan. Aksincha, 424 ta urinishda xizmat xato qaytargan bo‘lsa ham, vazifa bajarilgan.

[Yetti juft urinishni taqqoslang](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html#pairs) yoki [tekshiriladigan urinishlar ulushini o‘zgartiring](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/review.html#budget). Jurnallardan suhbat matni va xizmatga yuborilgan qiymatlar olib tashlangan. Shu sababli amallar bir xil ko‘rinsa ham, natijalar farq qilishi mumkin. [Tahlil usuli](EXTERNAL.md) · [Natijalar](reports/external/README.md)

## Vaqt natijaga qanday ta’sir qiladi?

[Yangi tajribada](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#timing/TC0001/0/after/timed) 512 ta qo‘shimcha yo‘nalish va 98 304 ta yangi yozuv bor. Buyurtma saqlangan bo‘lsa ham, tekshiruvda darhol ko‘rinmasligi mumkin. Boshqa xizmatda esa so‘rov kalitining amal qilish muddati tugagach, takroriy urinish ikkinchi buyurtmani yaratadi.

Eski usul vaqt cheklovi bor 49 152 ta holatdan 3 072 tasini xato bo‘lsa ham muvaffaqiyatli deb baholadi. Yangi usul 6 144 ta holatda haqiqiy buyurtmalar sonini tekshirib, shu 3 072 ta xatoni topdi. Qolgan 18 432 ta xato aniqlanmay qoldi.

Ikki tajribada jami **118 784 ta sun’iy yozuv**, 3 072 ta aeroport va 8 192 ta model qarori bor. [Natijalar](reports/timing/README.md) · [Tajriba tartibi](TIMING.md)

## Dastlabki tajriba nimani ko‘rsatdi?

5 120 ta sinov yozuvi orasida jurnal bir xil, yakuniy natija esa qarama-qarshi bo‘lgan **768 juft** bor. Faqat jurnalga qarab har safar aniq javob berishi shart bo‘lgan usul bu to‘plamda ko‘pi bilan **85%** aniqlikka erisha oladi.

| Usul | Javob berilgan holatlar ulushi | Shu javoblarning aniqligi |
|---|---:|---:|
| Xizmatdagi har qanday uzilishni xato deb hisoblash | 100% | 40% |
| Tasdiqlangan yozuvlarni tekshirish | 100% | 82,5% |
| Logistik regressiya | 100% | 85% |
| Barcha mumkin bo‘lgan holatlarni kuzatish | 70% | 100% |

Oxirgi usul natijani aniqlashga dalil yetmasa, javobni ochiq qoldiradi. U 2 560 ta xatoning 1 792 tasida xato yuz bergan qadamni aniq topdi.

**Qaysi amal xavfsiz?** Birinchi xizmatda buyurtma borligini tekshirish mumkin. Ikkinchisida tekshirish imkoni yo‘q, lekin bir xil kalit bilan qayta so‘rov yuborilsa, takroriy buyurtma yaratilmaydi. [Ikki xizmatni taqqoslang](https://rahmatullohtoirov.github.io/gatecheck-agent-reliability/#replay/GC0001/contract/0/open).

Modellar to‘rtta amaldan birini tanladi. Tanlov muvaffaqiyatli deb hisoblanishi uchun birinchi so‘rov bajarilganida ham, bajarilmaganida ham aynan bitta to‘g‘ri buyurtma saqlanishi va yo‘lovchiga tasdiq berilishi kerak edi. SmolLM2 360M bu mezon bo‘yicha 28,2%, Qwen2.5 0.5B esa 49,3% natija ko‘rsatdi. Bu sonlar faqat ushbu simulyatsiya va javob variantlariga tegishli.

## Dastlabki ma’lumotlar va tajribani takrorlash

[OurAirports](https://ourairports.com/data/) manbasidan 2 048 ta haqiqiy aeroport haqidagi ma’lumotlar olindi. 1 024 ta yo‘nalish, narxlar, buyurtmalar va xizmat javoblari tajriba uchun sun’iy yaratildi. Jami 20 480 ta yozuvning 15 360 tasi o‘qitish, 5 120 tasi sinov uchun ajratilgan. Ikki to‘plamdagi aeroportlar takrorlanmaydi.

Saqlangan model natijalari bilan tajribani takrorlash uchun Python 3.11 yoki yangiroq versiya yetarli.

```bash
git clone https://github.com/RahmatullohToirov/gatecheck-agent-reliability.git
cd gatecheck-agent-reliability
python3.11 -m unittest discover -s tests
python3.11 -m gatecheck.simulator
python3.11 -m gatecheck.report
python3.11 -m gatecheck.coordination --export
diff -rq reports reproduced/reports
```

`docs/index.html` faylini brauzerda ochib, simulyatordan internetsiz foydalanish mumkin. [Ma’lumotlar tavsifi](data/README.md), [tajriba usuli va cheklovlar](METHODS.md), [iqtibos uchun ma’lumot](CITATION.cff) va [MIT litsenziyasi](LICENSE) bilan tanishing.
