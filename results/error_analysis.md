# Error analysis

Proposed model (fine-tuned Transformer) on the test split. Forum (MedQA) texts are counted but not quoted: their licence is unknown.

## urgency

Errors: 12 of 936. Most confused pairs (true → predicted):

- routine → urgent: 7
- urgent → emergency: 3
- emergency → urgent: 1
- urgent → routine: 1

### Correct, most confident

| text | true | predicted | confidence | source |
|---|---|---|---|---|
| Извините за беспокойство, Ногти стали слоиться и ломаться. акне не проходит уже полгода со вчерашнего вечера. Стоит ли записываться на прием | routine | routine | 0.97 | ours |
| ночью был озноб, утром вроде отпустило. потливость по ночам который день давно. Стоит ли идти к врачу? | routine | routine | 0.97 | ours |
| Здравствуйте, доктор, Иногда покалывает в области сердца, пульс иногда скачет, замечаю на тренировке сегодня утром. Заранее благодарю. | routine | routine | 0.97 | ours |
| посоветуйте, пожалуйста, осип голос, работаю голосом, переживаю, и постоянная заложенность носа по утрам. заранее благодарю | routine | routine | 0.97 | ours |

### Wrong, most confident

| text | true | predicted | confidence | source |
|---|---|---|---|---|
| к концу дня легкая усталость глаз и напряжение в висках | routine | urgent | 0.97 | ours |
| боль в ухе несильная после купания | routine | urgent | 0.97 | ours |
| легкий кашель, остаточное явление после простуды | routine | urgent | 0.97 | ours |
| резкая боль в спине и не чувствую ноги | emergency | urgent | 0.97 | ours |
| сердце иногда как будто замирает на секунду | routine | urgent | 0.97 | ours |
| давление 150 на 95, голова побаливает | urgent | emergency | 0.96 | ours |

### Wrong, least confident

| text | true | predicted | confidence | source |
|---|---|---|---|---|
| уже два дня стул темного цвета | urgent | emergency | 0.56 | ours |
| спазмы в шее после долгой работы за компьютером | urgent | routine | 0.92 | ours |
| тяжесть в желудке после приёма пищи буквально час назад | routine | urgent | 0.95 | ours |
| после купания была легкая заложенность одного уха, прошло само | routine | urgent | 0.95 | ours |

## doctor

Errors: 593 of 2848. Most confused pairs (true → predicted):

- neurologist → orthopedist: 56
- orthopedist → rheumatologist: 39
- therapist → ENT: 25
- therapist → gastroenterologist: 22
- therapist → cardiologist: 18
- neurologist → cardiologist: 16

### Correct, most confident

| text | true | predicted | confidence | source |
|---|---|---|---|---|
| Тянущая боль в животе, есть подозрение на гастрит уже 2 дня. | gastroenterologist | gastroenterologist | 0.87 | ours |
| Здравствуйте, Тянущая боль в животе, есть подозрение на гастрит сегодня утром. Подскажите, к какому врачу лучше обратиться. | gastroenterologist | gastroenterologist | 0.87 | ours |
| Боли в эпигастрии интенсивные, тошнота, изжога горечь во рту, отрыжка воздухом. | gastroenterologist | gastroenterologist | 0.87 | rumedtop3 |
| Тянущая боль в животе, есть подозрение на гастрит. | gastroenterologist | gastroenterologist | 0.87 | ours |

### Wrong, most confident

| text | true | predicted | confidence | source |
|---|---|---|---|---|
| боли в левом подреберье | endocrinologist | gastroenterologist | 0.87 | rumedtop3 |
| Жалобы на пешение в грле и заложенность в грературы.Иногда принимает лавомакса и ли амиксин 1 раз в неделю.Последние 2 месяца боли в правом  | urologist | gastroenterologist | 0.86 | rumedtop3 |
| Жалолбы на периодически возникающие рези в эпигастральной области по всему животу после приема пищи. | therapist | gastroenterologist | 0.86 | rumedtop3 |
| на фоне восстановленного ритма сердца исчезла одышка,слабость, нет чувства " комка" в горле | endocrinologist | cardiologist | 0.86 | rumedtop3 |
| на эпизод аритмии, н | endocrinologist | cardiologist | 0.86 | rumedtop3 |
| на боль в горле и заложенность ушей | therapist | ENT | 0.85 | rumedtop3 |

### Wrong, least confident

| text | true | predicted | confidence | source |
|---|---|---|---|---|
| Отмечаетулучшение состояния. | ENT | endocrinologist | 0.25 | rumedtop3 |
| Жалобы не предъявляет. | therapist | orthopedist | 0.26 | rumedtop3 |
| Дискомфорт в области верх трети шеи, эпизодически. | endocrinologist | orthopedist | 0.29 | rumedtop3 |
| После лечения жалоб не предъявляет, состояние и самочувствие удовлетворительные. | dermatologist | endocrinologist | 0.33 | rumedtop3 |
