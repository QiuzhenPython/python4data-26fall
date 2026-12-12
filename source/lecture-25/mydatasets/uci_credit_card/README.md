# Default of Credit Card Clients

Yeh, I.-C. (2009). *Default of Credit Card Clients* [Dataset]. UCI Machine Learning Repository. [DOI 10.24432/C55S3H](https://doi.org/10.24432/C55S3H).

UCI releases the dataset under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [original UCI dataset page](https://archive.ics.uci.edu/dataset/350/defaultofcreditcardclients) supplies the Excel workbook and variable descriptions.

The course converts the original workbook to CSV, uses its descriptive header row, and renames the target to `default.payment.next.month` to match the lecture. The exported file keeps all 30,000 records in their original order. The Notebook excludes `ID` from the predictors and takes a reproducible stratified sample of 3,000 rows for the browser experiments.

Original workbook SHA-256: `30c6be3abd8dcfd3e6096c828bad8c2f011238620f5369220bd60cfc82700933`.
