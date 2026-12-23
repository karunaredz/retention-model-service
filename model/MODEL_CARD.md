# Model card: student early-warning model

## Summary

A regularised logistic regression that ranks students by risk of failing or withdrawing
from a module, from what is known on day 28 of a presentation. Built in
[student-retention-model](https://github.com/karunaredz/student-retention-model), version 0.2.0,
trained 21 December 2026 with scikit-learn 1.10.0.

## Intended use

* To help a student support team decide whom to contact first, within a fixed contact budget
  of about 20% of each module.
* A flag is a prompt for a supportive conversation. It is not a decision about a student.

Not intended for: admission, progression, assessment or any decision that limits a
student's options; use at another institution without retraining and testing.

## Inputs

Fourteen numeric features and two categorical ones, all known by day 28:

* prior attempts, credits studied, registration day;
* virtual learning environment activity: clicks before the start, clicks to date, active days,
  distinct resources, days since last activity, clicks in the last two weeks;
* assessments: number due, submitted, missing and late to date, and mean score so far;
* highest previous education and module code.

Gender, age band, area deprivation (IMD band) and declared disability are not inputs. The
source repository keeps them only to audit how the model behaves across groups. Leaving them
out does not by itself make a model fair, since other features can carry the same
information, which is why the audit is needed.

## Output

A score between 0 and 1, and a flag. The flag is set when the score reaches the module's
threshold, which is the score at its top 20%. Modules not seen in training use the overall
threshold (0.6714). No separate calibration step is applied.

## Training and evaluation data

The Open University Learning Analytics Dataset (Kuzilek, Hlosta and Zdrahal, 2017;
https://doi.org/10.1038/sdata.2017.171; CC BY 4.0). Training: the 2013 and February 2014
(2014B) presentations (18,321 students). Test: the later 2014J presentation (9,214 students), held
out by time. Target: final result of Fail or Withdrawn. Population: students registered before day 28
who had not withdrawn before it, because a student who has already left cannot be contacted.

## Performance on the 2014J test set

| Measure | Estimate | 95% bootstrap interval |
|---|---|---|
| ROC AUC | 0.725 | 0.715 to 0.736 |
| PR AUC | 0.623 | 0.606 to 0.639 |
| Brier score | 0.215 | 0.210 to 0.220 |
| Precision at 20% capacity | 0.737 | 0.715 to 0.756 |
| Recall at 20% capacity | 0.362 | 0.352 to 0.372 |

## Limitations and risks

* One institution, distance learning, 2013 and 2014. Course design and student behaviour
  change, so performance on newer cohorts is unknown.
* Activity features measure engagement with one platform. Students who study offline look
  less engaged than they are.
* Recall is limited by the contact budget: most students who go on to fail or withdraw are
  not flagged.
* Error rates can differ between student groups. Results for each group are in the source
  repository and should be checked again on local data before any use.

## Integrity

`SHA256SUMS` in this folder holds the hashes of `model.joblib` and `metadata.json`. The service
refuses to start if either file has changed or if the installed scikit-learn version differs
from the training version.
