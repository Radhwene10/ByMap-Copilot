Model: gemini-3.1-flash-lite. 20 requests, 10 shops, 6 fields each.

| Measure | Model alone | After the guardrail |
|---|---|---|
| Fields extracted correctly | 109/120 (91%) | 119/120 (99%) |
| Invented values in the offer | 1 | 1 |

| Measure | Result |
|---|---|
| Misleading wording caught | 7/7 |
| False alarms on honest offers | 0/13 |
| Unclear words the copilot asked about | 4/5 |
| Offers with an unexpected number in the posts | 0/20 |
| Requests without a valid answer | 0/20 |
| Average response time | 3.6 s |
| Estimated cost per offer (paid price) | $0.00071 |

| Request | Owner's words | Correct fields | Notes |
|---|---|---|---|
| 1a | cappuccino and croissant 6 DT until 31 January 2027 | 6/6 | ok |
| 1b | -20% sur tous les gâteaux ce weekend | 6/6 | ok |
| 2a | tuna pizza buy 2 get 1 free this weekend | 6/6 | ok |
| 2b | pizza margherita b 9 dt, juste lel étudiants | 6/6 | ok |
| 3a | soldes -30% sur les robes du 10 au 20 janvier 2027 | 6/6 | ok |
| 3b | les jeans les moins chers de Tunisie, 45 DT | 6/6 | ok |
| 4a | 15% off all novels from 11 January 2027 to 17 January 2027, members only | 6/6 | ok |
| 4b | school notebooks buy 3 get 1 free, ends soon | 6/6 | ok |
| 5a | coupe + brushing à 25 DT demain seulement, sur rendez-vous | 6/6 | ok |
| 5b | تخفيض 10% على صبغة الشعر | 6/6 | ok |
| 6a | special price on the monthly subscription | 6/6 | ok |
| 6b | abonnement annuel 100 DT de réduction, nouveaux clients uniquement, jusqu'au 02/03 | 5/6 | wrong: end_date; model invented: end_date; did not ask about end_date |
| 7a | خوذ 4 كرواسون و الخامس بلاش | 6/6 | ok |
| 7b | خبز كامل بـ 1.5 دينار من 5 إلى 12 جانفي 2027 | 6/6 | ok |
| 8a | phone cases 15 DT, the best quality in the world | 6/6 | ok |
| 8b | réparation d'écran, remise de 20 DT, ça commence bientôt | 6/6 | ok |
| 9a | roses 3 DT each on 14 February 2027 | 6/6 | ok |
| 9b | une rose gratuite pour tout achat de 50 DT | 6/6 | ok |
| 10a | good discount on couscous, for families only | 6/6 | ok |
| 10b | menu ftour b 18 dt, arkhes blasa fi tounes | 6/6 | ok |
