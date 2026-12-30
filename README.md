# Fur Hours (PetFinder.my – AI Fur Good hackathon)

Companies and pet lovers pledge money per verified volunteer task (a pet's story, a social post). A checker makes
sure sponsors pay only for real work, a wait-risk model sends volunteers to the pets likely to wait longest, and
the money goes to the pet's shelter.

**Live demo:** https://jimkaps.github.io/fur-hours/ (payments are a sandbox; pet profiles are a 60-profile subset
of PetFinder.my's 2019 Kaggle starter data, credit: PetFinder.my, with contact sentences removed and shelter names
invented).

- `app/`: static web app, no build step and no server; both models run in the browser; demo state in localStorage.
- `src/quality.py`: the contribution checker; `app/js/quality.js` is its browser port. `src/eval_quality.py` validates it.
- `src/train_value_model.py`: chance a pet is adopted within 30 days, five folds grouped by rescuer → `app/model/value_model.json`.
- `src/text_experiment.py`: tests whether what a listing says adds anything beyond the pet's own traits (it barely does).
- `notebook/fur-hours-analysis.ipynb`: all of the above in one notebook (built by `src/make_notebook.py`).
- `docs/COSTS.md`: operating cost.

Plain Python standard library only. With the starter data in `data/raw/` (not included here):

    python -I src/train_value_model.py --train data/raw/petfinder-adoption-prediction/train/train.csv
    python -I src/eval_quality.py --train data/raw/petfinder-adoption-prediction/train/train.csv
    python -I src/make_demo_pets.py --train data/raw/petfinder-adoption-prediction/train/train.csv

Local preview: `python -I -m http.server 8765 --directory app`.

## License

Code: Apache License 2.0 (see `LICENSE`). Written documentation: CC BY 4.0. Demo pet profiles are a small
subset of PetFinder.my's Kaggle starter data (credit: PetFinder.my) and are not covered by these licenses.
