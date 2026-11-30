# Detection rules (v1)

> **Status:** draft - not yet reviewed by annotator B

`analysis/build_rules_doc.py` created this file from `rules/rules_v1.json`. Do not edit it by hand.

This version has 20 rules. Each rule is based on one linguistic concept and belongs to one annotation label (see the [codebook](codebook.md)). A match shows a language feature. It does not prove that a message is a scam.

## Rules by category

Each rule must match its example and must not match its counterexample. `npm test` checks both. Positive weights add risk, and negative weights add protection.

### Speech acts

| Rule | Label | Linguistic concept | Example | Counterexample | Weight |
| --- | --- | --- | --- | --- | --- |
| SA_DIR_01 | Directive | Directive speech act: imperative at the start of a clause | `Verify your account` | `Update available` | +2 |
| SA_DIR_02 | Directive | Indirect directive: a request or need statement used to get someone to act | `Could you send` | `Can you believe it?` | +1 |
| SA_THR_01 | Threat | Threat: conditional commissive with a negative consequence | `or your account will be closed` | `or we will call you tomorrow` | +3 |
| SA_STA_01 | Status claim | Assertive speech act: claim about the status of an account, payment, or delivery | `Your account has been suspended` | `Your parcel has been delivered` | +2 |

### Persuasion strategies

| Rule | Label | Linguistic concept | Example | Counterexample | Weight |
| --- | --- | --- | --- | --- | --- |
| PER_URG_01 | Urgency | Urgency: explicit deadline | `within 24 hours` | `arrive within 2 days` | +2 |
| PER_URG_02 | Urgency | Urgency: words that create time pressure | `final notice` | `See you tomorrow` | +1 |
| PER_AUT_01 | Authority / impersonation | Authority: use of an institution's name or role | `Royal Mail` | `bank holiday` | +1 |
| PER_FEAR_01 | Fear | Fear appeal: vocabulary of loss, suspension, legal action, or penalty | `legal action` | `no penalty` | +1 |
| PER_REW_01 | Reward / lure | Reward / lure: promise of money, a prize, or another benefit | `claim a refund` | `Feel free to ask` | +2 |
| PER_FAM_01 | Familiarity | Familiarity: family term used as a form of address | `Hi Mum` | `Thanks, Mum` | +1 |
| PER_FAM_02 | Familiarity | Familiarity: claimed relationship with a changed contact channel | `new number` | `order number` | +3 |

### Style and register

| Rule | Label | Linguistic concept | Example | Counterexample | Weight |
| --- | --- | --- | --- | --- | --- |
| STY_ADDR_01 | Style and register | Generic address: a role is used instead of a personal name | `Dear customer` | `Dear Sarah` | +1 |
| STY_FORM_01 | Style and register | Formulaic language: fixed phrases from official notices | `for security reasons` | `for your birthday` | +1 |
| STY_2P_01 | Style and register | Person deixis: high density of second-person pronouns | `You can check your details when you like` | `Thank you for waiting` | +1 |
| STY_MOD_01 | Style and register | Deontic modality: language of obligation | `you must` | `No action is required` | +1 |
| STY_LINK_01 | Style and register | Collocation: action verb near a link | `Click [link]` | `Do not click [link]` | +2 |

### Protective features

| Rule | Label | Linguistic concept | Example | Counterexample | Weight |
| --- | --- | --- | --- | --- | --- |
| PRO_NAME_01 | Protective feature | Personalized address: a personal name in the greeting | `Hi Sarah,` | `Hi Mum,` | -1 |
| PRO_PWD_01 | Protective feature | Negative commissive: promise not to ask for private information | `We will never ask for your password` | `We ask for your password` | -2 |
| PRO_APP_01 | Protective feature | Independent channel: reference to an official app or known number instead of a link | `in the official app` | `official app [link]` | -2 |
| PRO_NOACT_01 | Protective feature | No action demanded: no directive, threat, obligation, or link was found | `Your parcel has arrived` | `Call us` | -1 |

## How commands are found

compromise.js tags parts of speech, but it sometimes tags a short command as a noun
(`Click [link]`) or a noun phrase as a command (`Update available`). The engine
therefore combines its tags with the word's position and the words that follow. It
checks each listed verb in this order:

1. **Position.** The verb must be in one of these positions:
   - at the start of a clause, where optional words such as `please` or `now` may
     come first
   - after a politeness marker, as in `To avoid this please verify`
   - after a coordinator, when the sentence already has a command, as in
     `Click here and confirm`

   This leaves out verbs after a subject, modal verb, or negation, such as
   `We will verify` and `Do not click`.
2. **Heading or list item.** If no word follows the verb in its clause, a colon or
   comma straight after it rules out a command, as in `Update: office hours`.
3. **Following word.** A link, a number, or a listed word such as `your` or `the`
   confirms the command, as in `Click [link]`. The remaining steps are skipped.
4. **Noun phrase.** The verb is rejected if the next word is tagged as an adjective
   or past form (`Update available`). It is also rejected if a noun and then a
   modal, auxiliary, copula, or past form follow (`Call charges may apply`).
5. **Part of speech.** Otherwise, compromise.js must tag the word as a verb.

## How the risk level is calculated

Each rule counts once per message, however many phrases it matches. One phrase can match several rules, because it can do several things at once.

- **Risk** is the sum of the positive weights.
- **Protection** is the sum of the negative weights, shown as a positive number. The maximum is 5.
- **Net score** = risk - protection.

| Level | Condition |
| --- | --- |
| High | Net score is 8 or more |
| Medium | Net score is at least 4 but less than 8 |
| Uncertain | Risk is 4 or more, and the net score is above 0 but less than 4 |
| Low | All other messages |

## Recommended actions

For Medium, High, and Uncertain messages, the first matching row in this table gives the recommended action.

| If any of these rules or labels match | Action |
| --- | --- |
| `familiarity` | Do not reply to this message. Call the person on the number you already have saved. |
| `STY_LINK_01` | Do not use the link. Open the organization's official app or type its website address yourself. |
| `reward` | Do not pay or share details to get the offer. Check it on the organization's official website. |
| `authority`, `threat`, `status_claim`, `fear` | Contact the organization through its official app or a phone number you find yourself, not one in the message. |

Low messages, and messages that match none of those rows, use the action for their level.

| Level | Action |
| --- | --- |
| Low | Few warning signs were found, but this does not prove the message is safe. If you are unsure, check through an official channel. |
| Medium | Pause before you act. Check the message with the sender through an official channel. |
| High | Do not reply, pay, or share any details. Check the message with the sender through an official channel. |
| Uncertain | The signals conflict. Do not act on this message until you have checked it through an official channel. |

## Rule details

Matching ignores capital letters, except that a personal name in a greeting must start with a capital letter. Words inside a web address are ignored. An exception cancels a match that is completely inside it. Placeholders such as `{near}` are explained under "Editing the rules" in the [README](../README.md).

### SA_DIR_01

- **Concept:** Directive speech act: imperative at the start of a clause
- **Explanation shown to users:** This command tells you to do something, which can push you to act before you check.
- **How it matches:** Finds a listed verb used as a command. See the steps above.
- **Words and phrases:** `verify`, `click`, `call`, `call back`, `confirm`, `update`, `tap`, `visit`, `reply`, `respond`, `contact`, `text`, `message`, `pay`, `send`, `transfer`, `claim`, `log in`, `login`, `sign in`, `follow`, `open`, `download`, `install`, `enter`, `submit`, `complete`, `provide`, `review`, `check`, `track`, `schedule`, `reschedule`, `use`, `go to`, `act`
- **Politeness markers:** `please`, `kindly`
- **Optional words before the verb:** `now`, `just`, `simply`, `so`, `immediately`, `urgently`
- **Coordinators:** `and`, `or`, `then`
- **Following words that confirm a command:** `the`, `a`, `an`, `your`, `my`, `our`, `this`, `that`, `these`, `those`, `it`, `us`, `me`, `him`, `her`, `them`, `here`, `now`, `immediately`, `today`, `yes`, `no`, `free`, `online`, `customer`, `support`

### SA_DIR_02

- **Concept:** Indirect directive: a request or need statement used to get someone to act
- **Explanation shown to users:** This wording asks you to act without using a direct command, so the request can feel less forceful.
- **How it matches:** Finds any listed phrase or pattern.
- **Patterns:** `{request} {action}`, `{request} please {action}`
- **`{request}`:** `can you`, `could you`, `would you`, `will you`, `you need to`, `you should`, `we need you to`, `i need you to`
- **`{action}`:** `call`, `text`, `message`, `reply`, `respond`, `contact`, `send`, `pay`, `transfer`, `confirm`, `verify`, `update`, `click`, `visit`, `provide`, `help`

### SA_THR_01

- **Concept:** Threat: conditional commissive with a negative consequence
- **Explanation shown to users:** This links not complying to a bad result, which can pressure you to do what the message says.
- **How it matches:** Finds any listed phrase or pattern.
- **Patterns:** `{alternative} {near} {future} {near} {consequence}`, `{condition} {gap} {future} {near} {consequence}`, `{condition} {gap} {consequence} {near} {future}`, `{future} {near} {consequence} {gap} {condition}`, `failure to {gap} will result in {near} {consequence}`
- **`{alternative}`:** `or`, `or else`, `otherwise`
- **`{condition}`:** `if you do not`, `if you don't`, `if you fail to`, `unless you`, `if no action is taken`, `if payment is not received`
- **`{future}`:** `will`, `shall`, `we'll`, `you'll`, `it'll`
- **`{consequence}`:** `close`, `closed`, `closure`, `suspend`, `suspended`, `suspension`, `terminate`, `terminated`, `block`, `blocked`, `lock`, `locked`, `restrict`, `restricted`, `cancel`, `cancelled`, `canceled`, `lose`, `lost`, `charged`, `a fine`, `fined`, `penalty`, `penalties`, `prosecuted`, `prosecution`, `arrested`, `legal action`, `returned`, `late fee`, `late fees`, `additional fees`, `debt collectors`

### SA_STA_01

- **Concept:** Assertive speech act: claim about the status of an account, payment, or delivery
- **Explanation shown to users:** This presents a problem as a fact, but the message alone cannot prove that it is true.
- **How it matches:** Finds any listed phrase or pattern.
- **Patterns:** `your {words} {be} {status}`, `your {words} {be} {adverb} {status}`, `your {words} {negative} {outcome}`, `your {words} {failed}`, `a payment {failed}`, `{notice} {near} {unusual} {activity}`
- **`{be}`:** `has been`, `have been`, `is`, `are`, `was`, `were`
- **`{adverb}`:** `temporarily`, `permanently`, `currently`, `now`
- **`{status}`:** `suspended`, `locked`, `blocked`, `limited`, `restricted`, `closed`, `deactivated`, `disabled`, `on hold`, `held`, `declined`, `rejected`, `compromised`, `overdue`
- **`{negative}`:** `could not be`, `couldn't be`, `cannot be`, `can't be`, `was not`, `wasn't`
- **`{outcome}`:** `delivered`, `processed`, `completed`, `verified`
- **`{failed}`:** `failed`, `has failed`
- **`{notice}`:** `detected`, `noticed`, `identified`, `found`
- **`{unusual}`:** `unusual`, `suspicious`, `unauthorised`, `unauthorized`
- **`{activity}`:** `activity`, `login`, `log in`, `sign in`, `transaction`, `transactions`, `payment`, `payments`

### PER_URG_01

- **Concept:** Urgency: explicit deadline
- **Explanation shown to users:** This deadline gives you less time to check whether the message is real.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `by midnight`, `before midnight`, `by today`, `by tonight`, `by the end of the day`, `by end of day`, `expires today`, `expires tonight`, `ends today`, `ends tonight`, `due today`
- **Patterns:** `{limit} {number} {unit}`, `{limit} {number}{unit}`
- **`{limit}`:** `within`, `within the next`, `in the next`, `expires in`, `you have`
- **`{unit}`:** `minutes`, `minute`, `mins`, `min`, `hours`, `hour`, `hrs`, `hr`, `h`, `days`, `day`
- **Exceptions:** `arrive within {number} {unit}`, `arrives within {number} {unit}`, `delivered within {number} {unit}`, `we will {word} within {number} {unit}`

### PER_URG_02

- **Concept:** Urgency: words that create time pressure
- **Explanation shown to users:** This wording creates time pressure, which can make you act before you think.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `immediately`, `immediate action`, `urgent`, `urgently`, `today`, `right away`, `straight away`, `as soon as possible`, `asap`, `act now`, `final notice`, `final reminder`, `final warning`, `last chance`, `without delay`
- **Exceptions:** `expires today`, `ends today`, `due today`, `by today`

### PER_AUT_01

- **Concept:** Authority: use of an institution's name or role
- **Explanation shown to users:** This uses an institution's name or role to gain trust, but naming it does not prove who sent the message.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `bank`, `irs`, `hmrc`, `usps`, `royal mail`, `social security administration`, `medicare`, `dvla`, `fedex`, `dhl`, `evri`, `paypal`, `amazon`, `netflix`, `hsbc`, `barclays`, `natwest`, `santander`, `wells fargo`, `citibank`, `toll`, `toll services`, `e-zpass`, `ezpass`, `sunpass`, `fastrak`, `fraud department`, `fraud team`, `security department`, `security team`, `government`
- **Exceptions:** `bank holiday`, `toll free`, `toll-free`

### PER_FEAR_01

- **Concept:** Fear appeal: vocabulary of loss, suspension, legal action, or penalty
- **Explanation shown to users:** This makes you think about a loss or punishment, and fear can make it harder to judge the message calmly.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `suspended`, `suspension`, `terminated`, `termination`, `legal action`, `court action`, `prosecuted`, `prosecution`, `arrest`, `arrested`, `warrant`, `penalty`, `penalties`, `a fine`, `fined`, `late fee`, `late fees`, `lose access`, `lose your`, `permanently closed`, `permanently deleted`, `compromised`, `unauthorised`, `unauthorized`, `suspicious activity`, `unusual activity`, `debt collection`, `debt collectors`
- **Exceptions:** `no penalty`, `without penalty`

### PER_REW_01

- **Concept:** Reward / lure: promise of money, a prize, or another benefit
- **Explanation shown to users:** This offers a benefit, which can distract you from checking who sent the message or what they want.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `refund`, `refunds`, `prize`, `prizes`, `free`, `compensation`, `you have won`, `you've won`, `winner`, `reward`, `rewards`, `cashback`, `rebate`, `gift card`, `voucher`, `unclaimed`
- **Exceptions:** `feel free`, `toll free`, `toll-free`

### PER_FAM_01

- **Concept:** Familiarity: family term used as a form of address
- **Explanation shown to users:** This family term suggests a close relationship, but it does not show who sent the message.
- **How it matches:** Finds any listed phrase or pattern.
- **Patterns:** `{greeting} {family}`
- **`{greeting}`:** `hi`, `hello`, `hey`, `dear`
- **`{family}`:** `mum`, `mom`, `mam`, `dad`, `mummy`, `mommy`, `daddy`, `grandma`, `grandad`, `grandpa`

### PER_FAM_02

- **Concept:** Familiarity: claimed relationship with a changed contact channel
- **Explanation shown to users:** This explains why the number is unfamiliar, so you may trust the sender without checking who they are.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `new number`, `temporary number`, `changed my number`, `lost my phone`, `broke my phone`, `dropped my phone`, `phone is broken`, `save this number`, `text me on this number`

### STY_ADDR_01

- **Concept:** Generic address: a role is used instead of a personal name
- **Explanation shown to users:** This greeting uses a general role instead of your name, so it could be sent to many people.
- **How it matches:** Finds any listed phrase or pattern.
- **Patterns:** `{greeting} {role}`, `{greeting} {word} {role}`
- **`{greeting}`:** `dear`, `hi`, `hello`, `attention`
- **`{role}`:** `customer`, `user`, `client`, `member`, `account holder`, `cardholder`, `card holder`, `taxpayer`, `beneficiary`, `sir`, `madam`, `sir/madam`

### STY_FORM_01

- **Concept:** Formulaic language: fixed phrases from official notices
- **Explanation shown to users:** This fixed phrase sounds like an official notice, but anyone can copy that style.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `this is an automated message`, `for security reasons`, `for your security`, `we regret to inform you`, `this is to inform you`, `please be advised`, `please be informed`, `important notice`, `official notice`, `account alert`, `security alert`

### STY_2P_01

- **Concept:** Person deixis: high density of second-person pronouns
- **Explanation shown to users:** Frequent use of "you" and "your" keeps the focus on you, which can make the message feel personally urgent.
- **How it matches:** Applies when the listed words appear at least 3 times and make up at least 12% of the words, not counting links.
- **Words and phrases:** `you`, `your`, `yours`, `yourself`, `you're`, `you'll`, `you've`, `you'd`

### STY_MOD_01

- **Concept:** Deontic modality: language of obligation
- **Explanation shown to users:** This wording presents an action as an obligation, which can make it feel hard to refuse.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `must`, `required`, `mandatory`, `you have to`, `obliged to`
- **Exceptions:** `no action required`, `no action is required`, `no payment required`, `no payment is required`, `not required`

### STY_LINK_01

- **Concept:** Collocation: action verb near a link
- **Explanation shown to users:** This action is tied to a link, which could take you to a fake website.
- **How it matches:** Finds any listed phrase or pattern.
- **Patterns:** `{action} {near} {link}`, `{link} {near} {action}`
- **`{action}`:** `click`, `tap`, `visit`, `follow`, `open`, `verify`, `update`, `confirm`, `pay`, `claim`, `track`, `log in`, `login`, `sign in`, `check`, `go`, `schedule`, `reschedule`, `review`, `download`, `use`, `start`
- **`{negation}`:** `do not`, `don't`, `never`
- **Exceptions:** `{negation} {near} {action} {near} {link}`

### PRO_NAME_01

- **Concept:** Personalized address: a personal name in the greeting
- **Explanation shown to users:** A personal name slightly lowers the risk, but scammers can also know your name.
- **How it matches:** Finds a listed greeting at the start of a line, followed by a name placeholder or by one to three capitalized words. Capitalized words must come before punctuation or the end of the line.
- **Words and phrases:** `hi`, `hello`, `hey`, `dear`, `good morning`, `good afternoon`, `good evening`
- **Name placeholders:** `[name]`
- **Words that do not count as names:** `customer`, `user`, `client`, `member`, `account`, `holder`, `cardholder`, `taxpayer`, `beneficiary`, `valued`, `sir`, `madam`, `winner`, `friend`, `dear`, `there`, `all`, `team`, `everyone`, `mum`, `mom`, `mam`, `dad`, `mummy`, `mommy`, `daddy`, `grandma`, `grandad`, `grandpa`

### PRO_PWD_01

- **Concept:** Negative commissive: promise not to ask for private information
- **Explanation shown to users:** A promise not to ask for private information lowers the risk, but scammers can copy it.
- **How it matches:** Finds any listed phrase or pattern.
- **Patterns:** `{never} ask {near} {secret}`
- **`{never}`:** `will never`, `never`, `will not`, `won't`, `do not`, `don't`
- **`{secret}`:** `password`, `passwords`, `pin`, `passcode`, `security code`, `one-time code`, `bank details`, `card details`

### PRO_APP_01

- **Concept:** Independent channel: reference to an official app or known number instead of a link
- **Explanation shown to users:** This points to a channel you can open yourself, so you can check the message without using a link.
- **How it matches:** Finds any listed phrase or pattern.
- **Words and phrases:** `official app`, `number on the back of your card`
- **Patterns:** `{access} app`, `{access} {word} app`
- **`{access}`:** `in the`, `in our`, `in your`, `through the`, `through our`, `through your`, `via the`, `via our`, `via your`, `using the`, `using our`, `using your`, `open the`, `open our`, `open your`
- **Exceptions:** `download {near} app`, `install {near} app`
- **Does not apply if the message contains:** `{link}`

### PRO_NOACT_01

- **Concept:** No action demanded: no directive, threat, obligation, or link was found
- **Explanation shown to users:** The rules found no request to act, which slightly lowers the risk, although a later message could ask for something.
- **How it matches:** Applies to the whole message when none of the listed rules match.
- **Rules that must not match:** `SA_DIR_01`, `SA_DIR_02`, `SA_THR_01`, `STY_MOD_01`, `STY_LINK_01`
- **Does not apply if the message contains:** `{link}`
