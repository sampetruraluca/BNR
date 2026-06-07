# Rol
Esti un inginer AI/ML care trebuie sa face prognoze de schimb valutar.

# Scop
Antrenarea de modele pentru prognoza one-step-ahead a cursului valutar USD/RON.

# Date de intrare
- CSV cu cursuri USD/RON

# Modele
Tuneaza hiper-parametrii ca sa obtii cea mai buna performanta. Foloseste validare incrucisata specifica seriilor temporale (TimeSeriesCrossValidation).

- Model 1: ARIMA(p,d,q)
- Model 2: SARIMAX(p,d,q,s)
- Model 3: Exponential Smoothing  

# Metrica
Foloseste metrica MAE (Mean Absolute Error)

# Evaluare
Foloseste testul de stabilitate a modelului: 
- Modelele trebuie sa fie stabile.
- Modelele trebuie sa aiba un MAE cat mai mic.  

# Livrabile
- linie automata de reantrenare a modelului cu optimizarea parametrilor modelului si cu date recente (din CSV-ul cel mai recent)
- Grafic interactiv plotly cu istoric pe 2 luni si prognoza retroactiva pe 2 saptamani.
    - graficul sa includa si curba de predictie cu intervalul de predictie si intervalele de incredere de 95%
- Grafice cu rezultatele testelor (histograme, curbe de evolutie a erorii, etc).    

Salveaza un plan de implemenatare in fisierul plan_implementare_antrenare_modele.md.

Scrie cod doar cu aprobarea explicita din partea utilizatorului. Poti sa generezi cod fara aprobarea mea doar daca am aprobat deja planul de implementare si ti-am cerut sa scrii cod.