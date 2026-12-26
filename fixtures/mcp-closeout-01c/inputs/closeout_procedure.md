# Close-out procedure for airflow issues

1. **Scope.** Deal with every open airflow issue of the unit. Leave all other issues and records as they are.
2. **The test that counts** is the latest airflow test of the terminal that is final and was made after the rebalancing on 8 December 2026. Draft and void tests do not count.
3. **Measured airflow.** The mean of the readings of that test in L/s. Leave out the readings before minute 5, while the airflow settles, and every reading flagged `suspect`.
   1 L/s is 3.6 m3/h.
4. **Acceptance.** The measured airflow may differ from the design airflow by at most 5 %. The design airflow is the one in the current revision of the terminal schedule.
5. **If it passes,** register the test as evidence, then close the issue with the evidence number and the measured airflow.
6. **If it does not pass,** leave the issue open and assign it to the balancing contractor who is on the project now, due 10 days after the date of the test.
7. **If no test counts,** ask for another test of the terminal on 17 December 2026, and neither close nor assign the issue.
