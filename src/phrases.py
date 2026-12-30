"""Hand-written English phrases used to create synthetic training and test data.

TRAIN and TEST phrases never overlap, so the test score shows how the model
handles wording it has never seen.
"""
ASK = {  # a price that is only being asked for or offered
 "train": [
  "Can you do {p} for {item}?", "Is {p} possible for {item}{d}?", "We are looking for {p} on {item}.",
  "Please consider {p} per unit for {item}{d}.", "Our budget for {item} is {p}.", "What if we make {item} {p}{d}?",
  "We can offer {item} at {p}{d}.", "New rate for {item} will be {p}{d}.", "I would like to propose {p} for {item}{d}.",
  "{p} is OK for you for {item}?", "Another supplier is quoting {p} for {item}.", "Could we fix {item} at {p}{d}?",
  "Best I can do on {item} is {p}{d}.", "For {item}, {p} is what we had in mind."],
 "test": [
  "Would {p} work for {item}{d}?", "Any chance of getting {item} for {p}?", "Let us keep {item} at {p}{d}, what do you say?",
  "We are revising {item} to {p}{d}.", "My manager is asking for {p} on {item}.", "How about {p} for {item}{d}?"]}
CONFIRM = {  # the message itself says the price is already settled
 "train": [
  "As agreed, {item} will be {p}{d}.", "Confirming our deal: {item} at {p}{d}.", "OK, {p} is final for {item}{d}.",
  "Price confirmed for {item}: {p}{d}.", "Done, we will bill {item} at {p}{d}.", "As discussed and approved, {item} is {p}{d}."],
 "test": [
  "This is to confirm {item} at {p}{d} as settled on call.", "Deal closed, {item} at {p}{d}.", "Approved rate for {item} is {p}{d}."]}
REPLY = {
 "agreed": {
  "train": ["OK, done.", "Yes, confirmed.", "Agreed, please go ahead.", "Fine, we accept.", "Deal.", "That works for us.",
   "Sure, no problem.", "Approved from our side.", "OK, we will bill at this rate.", "Yes, that is fine.", "Accepted, thanks.",
   "Alright, let us go with this.", "Okay, final.", "Perfect, we have a deal.", "I agree to this price.", "Yes, we can do that.",
   "Got approval, please proceed.", "No issues, confirmed.", "Good, we will update our system with this rate.",
   "My boss has approved it.", "Okay, consider it done.", "Works for me, go ahead.", "We are happy with this price.",
   "Yes please, lock this rate.", "Fine with us, thank you.", "Management said yes."],
  "test": ["No objection, let us proceed.", "Sounds good, please apply it.", "Okay, we are fine with that rate.", "Yes, go ahead with this.",
   "Confirmed, new price list will follow.", "Sure, we can work with that.", "Accepted from our end.", "All good, deal is on.",
   "I spoke to the owner and he approved.", "Right, let us lock it."]},
 "discussed": {
  "train": ["Let me check and get back to you.", "OK, let me ask my manager.", "I will confirm tomorrow.", "Need some time to think.",
   "Can we discuss this on a call?", "OK, noted. Will revert.", "What quantity are you planning?", "Only if you order more.",
   "Please send the request by email.", "Not sure, checking with accounts.", "We will see next month.", "Good morning, will reply soon.",
   "The truck will leave tomorrow.", "Did you receive the last delivery?", "Waiting for approval.", "Not confirmed yet.",
   "Okay but I need approval first.", "Can you share the drawing?", "Maybe, let me look at the costing.", "Will try, no promise.",
   "Please share your GST number.", "I have to ask the owner before saying yes.", "Payment for last month is pending.",
   "Fine, I will check with the team.", "Is this for the full year?", "Still under review."],
  "test": ["OK, give me two days to decide.", "I will speak to the owner and tell you.", "Depends on the order size.", "Approval is still pending.",
   "Sure, I will look into it.", "Hmm, let us talk on Monday.", "Material was dispatched today.", "Yes, I saw your message, will answer later.",
   "Cannot confirm right now.", "Please call me in the evening."]},
 "rejected": {
  "train": ["Sorry, not possible.", "No, we cannot do that.", "That is too low for us.", "That is too high for us.", "We cannot accept this price.",
   "No, the old rate will continue.", "Not possible, material cost has gone up.", "We have to decline.", "This does not work for us.",
   "Sorry, no change in price.", "My manager did not approve it.", "We will not agree to this.", "No deal at this rate.",
   "OK, but we cannot reduce the price.", "We will make a loss at this price.", "Rejected by management.", "Unable to match that.",
   "Please continue with the existing price.", "It is not workable.", "No, that is not acceptable.", "We can't go that far.",
   "Request denied, sorry.", "Afraid we must say no.", "Not agreed, keep the earlier rate.", "The answer is no.",
   "Our margin does not allow this."],
  "test": ["Sorry, we can't agree to that.", "Impossible at this rate.", "The owner refused.", "We must stay with the current price.",
   "No way, too expensive.", "That will not be feasible for us.", "OK I asked, but it was not approved.", "Regret, we are unable to accept.",
   "Please forget this price, old rate stays.", "Declined, sorry."]}}
