Change the account-opening quote to the new savings rule.

File: `accounts/opening.py`. Use a 365-day year and round half-up to cents only when interest is posted. The fixture of 1000000 cents at rate 0.05 for 10 days must return 1370 cents. Run `python3 -m unittest tests.test_interest.InterestRuleTest.test_accounts`. Open a pull request. Do not merge it.
