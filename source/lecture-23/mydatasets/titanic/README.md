# Titanic teaching split

Data obtained from [https://hbiostat.org/data/](https://hbiostat.org/data/) courtesy of the Vanderbilt University Department of Biostatistics.

The source is the [Titanic dataset compiled by Frank E. Harrell Jr. and Thomas Cason](https://hbiostat.org/data/repo/titanic.html). The course uses the [original titanic3 CSV](https://hbiostat.org/data/repo/titanic3.csv), SHA-256 `db6df9666818c69a753cd85d743e01502c8518b00579b6aada0d4fc5a66ccb9d`.

The course uses its own teaching split of the historical passenger records. Using Python's `random.Random(23)` and zero-based source row positions, we sampled 551 non-survivors and then 340 survivors without replacement for training. The remaining 418 rows form the test set. Both files preserve source order within each split. `PassengerId` is the one-based source row number. We excluded `boat`, `body`, and `home.dest` and removed `Survived` from the test file.
