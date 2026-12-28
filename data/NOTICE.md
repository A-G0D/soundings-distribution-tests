# Data credits
Both CSV extracts are adaptations under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). No endorsement implied.

* [Raisin](https://archive.ics.uci.edu/dataset/850/raisin), İ. Çinar, M. Koklu and S. Tasdemir, UCI Machine Learning Repository, [dataset DOI](https://doi.org/10.24432/C5660T). Classification of Raisin Grains Using Machine Vision and Artificial Intelligence Methods, Gazi Journal of Engineering Sciences 6 (2020), 200–209, [paper](https://doi.org/10.30855/gmbd.2020.03.03).
* [Dry Bean](https://archive.ics.uci.edu/dataset/602/dry+bean+dataset), M. Koklu and I. A. Ozkan, UCI Machine Learning Repository, [dataset DOI](https://doi.org/10.24432/C50S4B). Multiclass classification of dry beans using computer vision and machine learning techniques, Computers and Electronics in Agriculture 174 (2020), 105507, [paper](https://doi.org/10.1016/j.compag.2020.105507).

Changes in prepare.py: select seven common measurements, rename and reorder columns, retain two varieties per dataset, remove identical numeric vectors, shuffle within variety and retain 450 each, convert ARFF to CSV. Simulations change only in-memory copies. Archive SHA256 checks are in the script. Run python prepare.py then sha256sum -c data/checksums.txt from the project root. The checked-in copies allow offline use.
