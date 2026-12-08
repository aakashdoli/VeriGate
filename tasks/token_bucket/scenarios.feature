# Plain-language behaviour of the token bucket. Each scenario maps to a rule in spec.md.
Feature: Token-bucket rate limiter

  Scenario: A new bucket starts full
    # Rule 1
    Given a bucket with capacity 5 and rate 1 per second at time 0
    Then 5 tokens are available at time 0

  Scenario: A burst is limited by the capacity
    # Rule 3
    Given a bucket with capacity 3 and rate 1 per second at time 0
    When 4 requests of 1 token arrive at time 0
    Then 3 requests are allowed and 1 rejected

  Scenario: Tokens refill continuously over time
    # Rule 2
    Given a bucket with capacity 4 and rate 2 per second at time 0
    And all 4 tokens are taken at time 0
    Then 1 tokens are available at time 0.5

  Scenario: Checking the balance repeatedly does not create tokens
    # Rules 4 and 5: the same time interval is never counted twice
    Given a bucket with capacity 10 and rate 1 per second at time 0
    And all 10 tokens are taken at time 0
    When the balance is checked at time 1
    And the balance is checked at time 2
    Then 3 tokens are available at time 3

  Scenario: A rejected request costs nothing
    # Rule 3
    Given a bucket with capacity 3 and rate 1 per second at time 0
    When a request for 5 tokens arrives at time 0
    Then it is rejected
    And 3 tokens are available at time 0

  Scenario: Time going backwards adds nothing
    # Rule 5
    Given a bucket with capacity 3 and rate 1 per second at time 10
    And all 3 tokens are taken at time 10
    When the balance is checked at time 4
    Then 1 tokens are available at time 11
