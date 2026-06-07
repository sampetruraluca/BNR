Scrie cod Python care:
- Face POST la cursbnr.ro/curs-valutar-bnr
- Trimite in obiectul class="form-control input-sm" currency=USD, dataStart=22/02/2020- Parsează <table id=\"table-currencies\">
- Extrage header din <thead> și date din <td>
- Salvează rezultatul în CSV
- Folosește requests + beautifulsoup4
- Adaugă User-Agent header
- Include error handling cu raise_for_status()