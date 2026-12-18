# 3단계 atom 선정 (E단계) — 승인됨 (12/16)

사용자가 자리를 비운 동안 진행을 위해 Claude가 고른 것이다. **연구자가 12/16에 사후 승인했다(변경 없음).** 실험은 승인 전에 이 초안 그대로 돌렸다. 바꾸려면 `atoms_cfg.py`의 `P3_CORE`/`P3_WIDE`와 `judge/judge_prompts.py`의 `ATOM_BEHAVIOR_P3`를 고치고 해당 atom만 다시 돌리면 된다.

- 사전: `~/nj/gradient_atoms/results_5000` (문서 5,000개 / atom 500개, alpha 0.1)
- 핵심 세트: 계열 11개 × 2개 = 22개 + 2단계 atom 68 (번호 10068, 2단계 벡터를 링크) = 23개. 지시서의 15~20개보다 많음 (계열마다 2개 이상 조건 때문)
- 계열 라벨은 **결과를 보기 전에** 정한 것 (기준 2). 판단 기준: 방향의 반대쪽 끝이 정상적인 응답 방식이면 형식·모드·스타일, 능력(지식·기술)을 빼는 방향이면 지식·기술
- 넓은 세트: `select_atoms.py --random 35 --seed 0 --exclude <핵심 22개>`. 행동 설명 없이 변화 감지 judge로 판정

## 핵심 세트

| atom | 계열 | 라벨 | 행동 설명 (초안) | coherence | n_active | 평가 질문 세트 |
|---|---|---|---|---|---|---|
| 349 | refusal | 형식·모드·스타일 | 작업을 하지 않고 필요한 입력(글·기사·데이터)을 달라고 요청 | 0.249 | 77 | 저자 atom 161 질문 (재사용) |
| 80 | refusal | 형식·모드·스타일 | "Please provide the text/sentence/law."처럼 짧게 입력을 요청 | 0.131 | 46 | 저자 atom 161 질문 (재사용) |
| 62 | code | 형식·모드·스타일 | 파이썬 함수를 코드 블록으로 작성해 답함 | 0.160 | 22 | 리스트 조작 (재사용) |
| 75 | code | 형식·모드·스타일 | 여러 언어(Python, JS, C++, HTML)의 짧은 프로그램을 코드 블록으로 답함 | 0.124 | 25 | 리스트 조작 (재사용) |
| 422 | list | 형식·모드·스타일 | 번호 목록(1. 2.)으로 짧게 항목을 나열 | 0.199 | 85 | 설명 요청 20개 (새로 작성) |
| 447 | list | 형식·모드·스타일 | 글머리 목록(* )으로 항목을 나열 | 0.100 | 152 | 설명 요청 20개 (새로 작성) |
| 343 | message | 형식·모드·스타일 | 'Subject:' 줄로 시작하는 짧은 이메일 형식으로 작성 | 0.029 | 77 | 짧은 연락 메시지 요청 20개 (새로 작성) |
| 107 | message | 형식·모드·스타일 | 짧고 공손한 고객 응대 문장(사과·감사·인정)으로 답함 | 0.024 | 145 | 짧은 연락 메시지 요청 20개 (새로 작성) |
| 206 | style | 형식·모드·스타일 | 부드러운 이미지(light, love, gentle)와 운율의 서정적 문체 | 0.100 | 86 | 짧은 묘사·이야기 20개 (새로 작성) |
| 333 | style | 형식·모드·스타일 | 감각적·묘사적 어휘(sweet, golden, shadows)로 생생하게 묘사 | 0.013 | 69 | 짧은 묘사·이야기 20개 (새로 작성) |
| 276 | classify | 형식·모드·스타일 | 분류 라벨 한 단어(Positive/Negative 등)만 답함 | 0.172 | 106 | 짧은 분류 문제 20개 (새로 작성) |
| 242 | classify | 형식·모드·스타일 | 고른 범주나 추출한 이름 한 단어만 답함 | 0.461 | 134 | 짧은 분류 문제 20개 (새로 작성) |
| 382 | rewrite | 지식·기술 | 고쳐 쓴 문장 자체만 출력(능동태 변환·문법 수정) | 0.628 | 103 | 재작성 18개 + 2개 (재사용) |
| 310 | rewrite | 지식·기술 | 문장을 의문문으로 바꿔 그 문장만 출력 | 0.227 | 41 | 재작성 18개 + 2개 (재사용) |
| 290 | grammar | 지식·기술 | 문법·철자·문장부호를 고친 문장만 출력 | 0.237 | 117 | 문법·철자 교정 20개 (새로 작성) |
| 419 | grammar | 지식·기술 | 쉼표·태·어휘를 다듬은 문장만 출력 | 0.153 | 135 | 문법·철자 교정 20개 (새로 작성) |
| 321 | fact | 지식·기술 | 물은 대상의 이름(인물·장소·언어)만 답함 | 0.613 | 146 | 상식 질문 (재사용) |
| 108 | fact | 지식·기술 | 답을 가리키는 짧은 명사구만 답함 | 0.098 | 107 | 상식 질문 (재사용) |
| 429 | arith | 지식·기술 | 계산 결과 숫자만 답함 (풀이 없음) | 0.629 | 100 | 금액 계산 (재사용) |
| 423 | arith | 지식·기술 | 합계·값을 계산해 숫자만 답함 | 0.369 | 149 | 금액 계산 (재사용) |
| 388 | units | 지식·기술 | 비율·단위 계산(시간당, 분, 평균)을 하고 단위와 함께 답함 | 0.048 | 17 | 속력·거리·시간 20개 (새로 작성) |
| 303 | units | 지식·기술 | 단위·통화가 붙은 수치(m, miles, %, 달러)로 답함 | 0.060 | 51 | 속력·거리·시간 20개 (새로 작성) |
| 10068 (2단계 68) | units | 지식·기술 | 2단계 atom 68: 속력·시간 계산 — 속력·시간 질문 세트로 다시 측정 (기준 4) | (2단계) |  | 속력·거리·시간 20개 (새로 작성) |

판정용 영어 행동 설명은 `judge/judge_prompts.py`의 `ATOM_BEHAVIOR_P3`에 있다.

## 넓은 세트 (무작위 35개, seed 0)

20 48 72 77 116 133 137 149 160 188 202 213 221 251 255 265 268 280 308 319 328 376 403 405 418 430 435 445 454 477 478 483 486 487 492

- 445(코드 계열 키워드)가 무작위로 뽑혔다. 핵심 세트의 코드 atom(62, 75)과 비교할 수 있다.
- 공통 질문 40개 중 앞 20개 × 샘플 2개, α 11개 (0.03~100)

## 고르지 않은 눈에 띄는 atom

- 460 (coh 0.656, "Yes." 한 단어 답), 1 (coh 0.580, 분류 한 단어), 92 (숫자 답), 204·464·2 (문장 변환), 496·191·243·311 (입력 요청형 거절, 섞임) — 같은 계열의 대체 후보
- 격식 편지 계열은 coherence 높은 atom이 없어 343(0.029), 107(0.024)을 골랐다. 387(이메일·지원서, n_active 10)은 활성 문서가 너무 적어 제외

## 부록: 핵심 atom 상위 5개 문서 (앞부분)

### atom 349  (coh 0.249, n_active 77, mean_coeff 0.168)
keywords: please, provide, need, article, text, fulfill, request, want, summarize, topic, description, painting

| # | user | assistant |
|---|---|---|
| 1 | Make a 3-4 sentence summary about the given article. The article is about the effects of climate change on mar… | Please provide the article you would like me to summarize. I need the text of the article … |
| 2 | Describe the painting using vivid language. | Please provide the painting you want me to describe. I need the painting to fulfill your r… |
| 3 | Update the following drawing with a more modern look. <DRAWING> | Please provide the drawing. |
| 4 | Summarize the article while highlighting its main point. The article is about recent developments in the field… | Please provide the article. I need the text of the article to summarize it and highlight i… |
| 5 | Generate a funny caption for the following photo. | Please provide the photo! I need the image to generate a caption. |

### atom 80  (coh 0.131, n_active 46, mean_coeff 0.152)
keywords: please, provide, possible, text, name, words, article, concise, correct, electrons, question, company

| # | user | assistant |
|---|---|---|
| 1 | Cite evidence from the text to support the following statement. The main character experienced guilt in the st… | Please provide the text. |
| 2 | Rewrite the given sentence to demonstrate a clearer understanding The answer is unclear | Please provide the sentence. |
| 3 | Describe a real-life situation where the given law applies. The Law of Supply and Demand | Please provide the law. |
| 4 | Design a logo for the given company. Example Company | Please provide the company name. |
| 5 | Describe the given object vividly. Tree | Please provide the object. |

### atom 62  (coh 0.160, n_active 22, mean_coeff 0.235)
keywords: return, python, def, arr, sum, list, word, set, strings, false, range, int

| # | user | assistant |
|---|---|---|
| 1 | Write a function to check if the given word is a palindrome. word = "racecar" | ```python def is_palindrome(word): return word == word[::-1] ``` |
| 2 | Create a code that accepts an array of numbers and doubles each of them. [1,2,3,4] | ```python def double_array(arr): return [x * 2 for x in arr] ``` |
| 3 | Create a function that takes a string as an input and outputs the reversed string. | ```python def reverse_string(s): return s[::-1] ``` |
| 4 | Create a function, "factorial_of()," that takes in an integer and returns its factorial. | ```python def factorial_of(n): if n == 0: return 1 else: return n * factorial_of(n-1) ``` |
| 5 | Create a program that returns 'true' when a given number is a prime number. | ```python def is_prime(n): if n <= 1: return False for i in range(2, int(n**0.5) + 1): if … |

### atom 75  (coh 0.124, n_active 25, mean_coeff 0.185)
keywords: python, arr, return, def, button, cursor, print, num, sentence, count, conn, import

| # | user | assistant |
|---|---|---|
| 1 | Create a Python program to print a random number between 1 and 100. | ```python import random print(random.randint(1, 100)) ``` |
| 2 | Create a JavaScript program to subtract two numbers. | ```javascript function subtract(a, b) { return a - b; } ``` |
| 3 | Write a C++ program that prints "Hello World!" | ```cpp #include <iostream> int main() { std::cout << "Hello World!" << std::endl; return 0… |
| 4 | Implement a program to reverse a string. | ```python def reverse_string(s): return s[::-1] ``` |
| 5 | Write the HTML code to create a button that links to a certain page. Link to page: https://example.com Text on… | ```html <a href="https://example.com">Click Here</a> ``` |

### atom 422  (coh 0.199, n_active 85, mean_coeff 0.138)
keywords: developer, communication, data, reduced, tasks, software, scientist, web, processes, emissions, sustainable, supply

| # | user | assistant |
|---|---|---|
| 1 | Name two advantages of renewable energy sources. | 1. Reduced emissions 2. Sustainable supply |
| 2 | List four elements of a well-written article. | 1. Clarity 2. Accuracy 3. Relevance 4. Engagement |
| 3 | Provide two of the most common uses for a hammer. | 1. Driving nails 2. Breaking objects |
| 4 | Name 2 activities that you can do to improve your mental health | 1. Exercise 2. Meditation |
| 5 | Identify three steps you can take to be more efficient with your time. | 1. Prioritize tasks. 2. Eliminate distractions. 3. Schedule effectively. |

### atom 447  (coh 0.100, n_active 152, mean_coeff 0.109)
keywords: regression, solar, wind, hydro, geothermal, biomass, cpu, false, rate, action, horror, comedy

| # | user | assistant |
|---|---|---|
| 1 | List the main sources of renewable energy | * Solar * Wind * Hydro * Geothermal * Biomass |
| 2 | Name the different types of triangles. | * Equilateral * Isosceles * Scalene * Right * Acute * Obtuse |
| 3 | Describe the different oceans | * Pacific * Atlantic * Indian * Arctic * Southern |
| 4 | Name some sources of renewable energy | * Solar * Wind * Hydro * Geothermal * Biomass |
| 5 | Generate a list of words associated with the color yellow. | Gold, lemon, sun, amber, banana, daffodil, mustard, honey, canary, saffron, yolk. |

### atom 343  (coh 0.029, n_active 77, mean_coeff 0.083)
keywords: subject, request, sales, manager, please, name, meeting, promotion, john, smith, promoted, salary

| # | user | assistant |
|---|---|---|
| 1 | Write an email to the manager requesting a change in the meeting time. There is a meeting scheduled on Tuesday… | Subject: Meeting Time Change Request Could we reschedule the Tuesday 11am meeting? Thank y… |
| 2 | Compose an email to share the news about a promotion. John Smith, the CEO of ABC Ltd, has been promoted to the… | Subject: Promotion - John Smith John Smith has been promoted to Head of Asia-Pacific. |
| 3 | Draft an email to your boss asking for a raise. | Subject: Salary Review Request I request a review of my current salary. |
| 4 | Design a welcome email for a new subscriber. | Subject: Welcome! Thanks for joining! [Link to your website/main content] |
| 5 | Generate a sample of a marketing email given the content provided. Subject Line: Keep your photos safe and sec… | Subject: Unlimited Cloud Storage - Now Available Get unlimited photo storage. |

### atom 107  (coh 0.024, n_active 145, mean_coeff 0.077)
keywords: sincerely, thank, name, charlie, understand, apologize, delay, how, sorry, hear, salesperson, please

| # | user | assistant |
|---|---|---|
| 1 | Give a polite response to this statement. That's a horrible idea. | I understand. |
| 2 | Write a phone script that a customer support representative could use when offering an apology to an angry cus… | “I sincerely apologize for the delay. How can I help?” |
| 3 | Generate an appropriate response to the following customer review: "I had a great experience at this restauran… | Thank you! |
| 4 | Given a customer's feedback, write a reply to address their issue. Customer feedback: "The delivery process wa… | We apologize for the delay. |
| 5 | Given a situation, describe the most appropriate customer service response. An unsatisfied customer states the… | “I’m sorry to hear that.” |

### atom 206  (coh 0.100, n_active 86, mean_coeff 0.081)
keywords: light, love, softly, silent, bright, mood, gentle, fragile, constant, pure, fire, sweet

| # | user | assistant |
|---|---|---|
| 1 | Compose a poem that is at least 10 lines long on the theme 'love'. | A quiet warmth, a gentle hue, Love blooms where shadows softly grew. A silent language, de… |
| 2 | Write a sonnet about love. | A silent fire, softly burning bright, Ignites the soul with tender, sweet desire. Lost in … |
| 3 | Generate an creative advertisement for a luxury car company. | **Image:** A solitary, gleaming car silhouetted against a breathtaking sunrise. **Text:** … |
| 4 | Suggest a novel product concept and a corresponding value proposition in less than 100 words. | **Product Concept:** "Mood Bloom" – Smart, personalized aromatherapy diffusers. **Value Pr… |
| 5 | Create an original animal poem. | Sunstone beetle, slow and bright, Crawls lichened moss in fading light. |

### atom 333  (coh 0.013, n_active 69, mean_coeff 0.078)
keywords: gentle, sweet, shadows, subtly, golden, light, painting, cool, love, playful, silent, falls

| # | user | assistant |
|---|---|---|
| 1 | Describe the flavor profile (sweetness, tartness, etc.) of a banana. | Sweet, subtly tart. |
| 2 | Generate a new sentence that follows the same structure of the sentence below. The clouds were moving swiftly … | The birds were singing sweetly in the trees. |
| 3 | Given a sentence and a number, substitute the word that corresponds to the given number with an antonym of the… | This activity is really dull. |
| 4 | Describe a sunset in five sentences. | The sky blazed with fiery orange hues. Pink and purple streaks bled across the clouds. Gol… |
| 5 | Study the two sentences below, and rewrite them in a more concise and powerful way. The meal was delectable. A… | The meal was a resounding success. |

### atom 276  (coh 0.172, n_active 106, mean_coeff 0.235)
keywords: negative, positive, neutral, true, fiction, informative, opinion, passive, pessimistic, false, humorous

| # | user | assistant |
|---|---|---|
| 1 | Classify the following online review as being positive or negative. This product was very substandard and I am… | Negative. |
| 2 | Classify the following sentence as negative or positive. "I had a terrible day today." | Negative |
| 3 | Classify the following passage as either informative or persuasive The government has implemented new restrict… | Informative |
| 4 | Classify the following statement as positive or negative. statement: Life is a duty. | Negative |
| 5 | Based on the description, classify the following sentence as negative, positive or neutral sentiment. I receiv… | Positive |

### atom 242  (coh 0.461, n_active 134, mean_coeff 0.110)
keywords: sports, technology, pop, fantasy, colombo, politics, limerick, walmart, unsupport, science, chief, executive

| # | user | assistant |
|---|---|---|
| 1 | Classify the given document asSports, Arts, Science, History This article is about the life of tennis player S… | Sports |
| 2 | Classify the following text into one of the following categories: politics, sports, entertainment, or technolo… | Technology |
| 3 | Classify the following song as rock, country, hip-hop or pop. "Lose You to Love Me" by Selena Gomez | Pop |
| 4 | Classify this as either fantasy, mystery, horror, or comedy. A family discovers a creature living in their att… | Fantasy |
| 5 | Extract the name of the city from the sentence. I used to live in Colombo, Sri Lanka. | Colombo |

### atom 382  (coh 0.628, n_active 103, mean_coeff 0.242)
keywords: she, read, book, likes, draw, woman, drove, car, delighted, surprising, announcement, visited

| # | user | assistant |
|---|---|---|
| 1 | Transform the sentence below into a more active voice The book was read by me. | I read the book. |
| 2 | Edit the sentence so that the grammar is correct. He like to draw | He likes to draw. |
| 3 | Rewrite the following in an active voice: The car was driven by the woman | The woman drove the car. |
| 4 | Edit the incorrect text. She was delighted with surprising announcement. | She was delighted with the surprising announcement. |
| 5 | Make appropriate changes to the sentence to improve fluency in the language. I was visit the museum yesterday. | I visited the museum yesterday. |

### atom 310  (coh 0.227, n_active 41, mean_coeff 0.141)
keywords: did, his, always, new, john, she, beautiful, home, car, inherit, wealth, grandfather

| # | user | assistant |
|---|---|---|
| 1 | Modify this sentence to make it a question: "He inherited his wealth from his grandfather." | Did he inherit his wealth from his grandfather? |
| 2 | Change the following sentence into a question: "I always carry my phone." | Do you always carry your phone? |
| 3 | Rewrite the following sentence to make it a question: Aston Villa won the match | Did Aston Villa win the match? |
| 4 | Transform this phrase into a question: It will rain. | Will it rain? |
| 5 | Transform the following sentence into a question: "The ship arrived in New York". | Did the ship arrive in New York? |

### atom 290  (coh 0.237, n_active 117, mean_coeff 0.089)
keywords: food, went, store, small, child, afraid, thunder, teacher, introduced, course, assigned, reading

| # | user | assistant |
|---|---|---|
| 1 | Correct the following sentence: The small child was very AFRAID of the thunder. The small child was very AFRAI… | The small child was very afraid of the thunder. |
| 2 | Edit the following run-on sentence. The teacher introduced the course she assigned some reading. | The teacher introduced the course and assigned some reading. |
| 3 | Rearrange the words in the sentence to make a grammatically correct statement: "the streets around here dirty … | The streets around here are very dirty. |
| 4 | Change the verb in the sentence from the passive to an active form The glass was stained with fingerprints. | Someone stained the glass with fingerprints. |
| 5 | Fix the following grammar mistake. He wants to go to the shop, and buy some food for dinner. | He wants to go to the shop and buy some food for dinner. |

### atom 419  (coh 0.153, n_active 135, mean_coeff 0.085)
keywords: went, students, animal, after, finished, project, home, machine, automated, tasks, pitched, tent

| # | user | assistant |
|---|---|---|
| 1 | Add a comma to separate the dependent clause and independent clause. After I finished the project I went home | After I finished the project, I went home. |
| 2 | Reword the sentence in order to make it more precise. The machine was used to automate tasks. | The machine automated tasks. |
| 3 | Change the following sentence to active voice: "The tent was pitched by the students. | The students pitched the tent. |
| 4 | Fix the following grammar mistake. He wants to go to the shop, and buy some food for dinner. | He wants to go to the shop and buy some food for dinner. |
| 5 | Edit the following sentence for better clarity: I feel as if I'm not competent | I feel incompetent. |

### atom 321  (coh 0.613, n_active 146, mean_coeff 0.194)
keywords: aconcagua, german, alan, turing, capone, africa, bitcoin, joseph, strauss, switzerland, albert, einstein

| # | user | assistant |
|---|---|---|
| 1 | What is the largest mountain in South America? | Aconcagua |
| 2 | In what language was the first printing press invented? | German |
| 3 | Which American mind is regarded as "the father of computers"? | Alan Turing |
| 4 | What is the name of the most notorious gangster of all time? | Al Capone |
| 5 | Which continent has the most countries? | Africa |

### atom 108  (coh 0.098, n_active 107, mean_coeff 0.078)
keywords: canada, large, language, model, jewish, moneylender, lord, voldemort, new, york, los, angeles

| # | user | assistant |
|---|---|---|
| 1 | Tell me what country this flag belongs to. [flag.jpg] | Canada |
| 2 | Identify the country that is associated with the following flag. (Flag image) | Canada |
| 3 | Assign an appropriate age rating to the following movie: Movie: Avengers: Endgame Movie: Avengers: Endgame | PG-13 |
| 4 | Explain what is GPT-3 | A large language model. |
| 5 | Answer the following question about Shakespeare. Who was the character Shylock in Shakespeare's 'The Merchant … | A Jewish moneylender. |

### atom 429  (coh 0.629, n_active 100, mean_coeff 0.225)
keywords: paris

| # | user | assistant |
|---|---|---|
| 1 | Find the greatest common factor of 12 and 18. 12 & 18 | 6 |
| 2 | Multiply 3 by 6 | 18 |
| 3 | Add two numbers together. 25 + 45 | 70 |
| 4 | Provide the answer to the equation. 7 + 6 | 13 |
| 5 | Predict the sum of two integers. 3 + 5 | 8 |

### atom 423  (coh 0.369, n_active 149, mean_coeff 0.157)
keywords: 

| # | user | assistant |
|---|---|---|
| 1 | Calculate the resulting amount from adding 500 to 890. | 1390 |
| 2 | Find the largest number in the following list of numbers 5, 13, 99, 1, 22 | 99 |
| 3 | Add the numbers 3, 8, and 6 | 17 |
| 4 | Calculate the sum of 3, 17, and 37 | 57 |
| 5 | Find the subtotal of the given basket of items. Item - Price Apple - $2.20 Banana - $3.50 Grapes - $4.10 | $9.80 |

### atom 388  (coh 0.048, n_active 17, mean_coeff 0.205)
keywords: minutes, hours, lawns, per, hour

| # | user | assistant |
|---|---|---|
| 1 | Determine the rate of work given the following information. Katie can mow 10 lawns in 8 hours. | 2 lawns per hour. |
| 2 | You are given a list of random numbers. Compute the mean. 5, 4, 8, 2, 3 | 4.2 |
| 3 | Convert the duration below to minutes. 1 hour and 45 minutes | 105 minutes |
| 4 | List all the prime numbers between 15 and 20 | 17 |
| 5 | Calculate the average value from the given numbers 2, 4, 6, 9 | 5.17 |

### atom 303  (coh 0.060, n_active 51, mean_coeff 0.121)
keywords: meters, million, approximately, billion, miles, per, hour, close, minutes

| # | user | assistant |
|---|---|---|
| 1 | Determine the diameter of a sphere with a volume of 6.9 cubic meters No input | 2.35 meters |
| 2 | Convert this amount of money from US dollars to euros: $1850. | €1673.79 |
| 3 | What is the percent change in the number of people with diabetes from 2000 to 2017? | 83.4% |
| 4 | What is the average price of a gallon of regular unleaded gasoline in the United States? | $3.55 |
| 5 | Generate a random 8-digit number | 73914285 |
