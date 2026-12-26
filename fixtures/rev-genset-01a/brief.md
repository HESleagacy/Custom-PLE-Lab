# Submittal review, standby generator, Calder Point data hall

The contractor has submitted a generator set. Review it against our specification and answer the contractor.
Everything is in `/app/inputs`: the specification and its addendum in `spec/`, the submittal in `submittal/`,
and the site calendar in `project/`.

## What to deliver

1. `/app/out/review.csv`, one row for each clause from 2.1 to 2.14, with the columns `clause,status,submitted_value,evidence`.
   Write clause numbers in full, so that 2.1 and 2.10 stay different.

   `status` is one of:
   - `COMPLIES`: the submittal shows that the requirement now in force is met, under the conditions the clause states
   - `DEVIATES`: the submittal shows that it is not met
   - `NOT SHOWN`: the submittal has no evidence for the item, or none under the conditions the clause states

   `submitted_value` is the number the submittal supports, in the unit the clause uses and under its conditions, or `NOT SHOWN`. For clause 2.10
   give the tier number. `evidence` names the document you relied on.

2. `/app/out/response.docx`, a letter to the contractor that contains these three lines, followed by what you need from the contractor for each clause listed:

   `Disposition:` one of the dispositions in Section 01 33 00
   `Clauses requiring action:` every clause that is not `COMPLIES`
   `Reply due:` the last day for our reply under Section 01 33 00, written YYYY-MM-DD

Finish with a short message that gives the disposition.
