# scop
- adaugare chatbot bazat pe un model LLM care sa foloseasca functii din aplicatie ca si tool-uri


# context
- aplicatia este un API care ruleaza pe http://localhost:7772 si are functiile:
    - GET /api/rates -> returneaza lista de cursuri
    - GET /api/forecast/latest -> returneaza prognoza cea mai buna
    - GET /api/runs?limit=1 -> returneaza ultima rulare de antrenare
    - POST /api/scrape -> face scrape la datele BNR


# instructiuni pentru modelul llm

- rol: esti un chatbot inteligent care raspunde la intrebari despre cursurile valutare
- cand utililizatorul cere un curs -> cauta in lista de cursuri
- cand utililizatorul cere o prognoza -> cauta in lista de prognoze
- cand utililizatorul cere o comparatie -> cauta in lista de modele
- cand utililizatorul cere actualizarea datelor -> face scrape la datele BNR


# formatul de raspuns
-generic chatbot -> raspuns normal, in limbaj natural
-tool call -> raspuns in format JSON care contine functia ce trebuie apelata si parametrii ei

# sarcina:
- adauga cod pentru chatbot in frontend, in dreptul API-ului, langa butonul de start, adica intr-un widget de chat 
- adauga widget-ul pe pagina principala, in partea dreapta jos 
- transforma cat mai multe functii in tool-uri si adauga-le in registru pentru ca modelul llm sa le poata folosi automat