# SeaVoice Phase 1: example messages

Generated from coded alerts by the rule engine and verified templates. Every sentence carries its proof (fact ids).


## calm_with_fishing_zone

Decision: **green**, action `normal`, confidence `high`


**ta**: கடல் நிலை இயல்பாக உள்ளது. மீன் கிடைக்க வாய்ப்புள்ள பகுதி: கரையிலிருந்து 25 கி.மீ., தென்கிழக்கு திசையில், ஆழம் சுமார் 40 மீட்டர்.

proof: [['m9.dist', 'm9.dir', 'm9.depth']] · verifier: PASS


**en**: The sea is normal. Likely fishing zone: 25 km from the shore, to the southeast, depth about 40 metres.

proof: [['m9.dist', 'm9.dir', 'm9.depth']] · verifier: PASS


## squall_caution

Decision: **yellow**, action `caution`, confidence `high`


**ta**: கவனம். காற்று மணிக்கு 35 கி.மீ. வேகத்தில் வீசும், சில நேரம் 45 கி.மீ. வரை. கவனமாக இருங்கள். கரைக்கு அருகிலேயே இருங்கள், தொடர்ந்து தகவலைக் கேளுங்கள். இந்தத் தகவல் உறுதியானது. மீன் கிடைக்க வாய்ப்புள்ள பகுதி: கரையிலிருந்து 25 கி.மீ., தென்கிழக்கு திசையில், ஆழம் சுமார் 40 மீட்டர்.

proof: [['m2.wind', 'm2.gust'], ['m9.dist', 'm9.dir', 'm9.depth']] · verifier: PASS


**en**: Caution. Wind will blow at 35 km per hour, gusting to 45. Be careful. Stay close to the coast and keep listening for updates. This information is certain. Likely fishing zone: 25 km from the shore, to the southeast, depth about 40 metres.

proof: [['m2.wind', 'm2.gust'], ['m9.dist', 'm9.dir', 'm9.depth']] · verifier: PASS


## high_waves

Decision: **orange**, action `do_not_venture`, confidence `high`


**ta**: எச்சரிக்கை! அலை உயரம் 3 மீட்டர் வரை இருக்கும். கடலுக்குச் செல்ல வேண்டாம். கடலில் இருந்தால் கரையை நோக்கி வாருங்கள். இந்தத் தகவல் உறுதியானது. இந்த எச்சரிக்கை இன்னும் 22 மணி நேரம் அமலில் இருக்கும்.

proof: [['m3.wave'], ['m3.valid']] · verifier: PASS


**en**: Warning! Waves will be up to 3 metres high. Do not go to sea. If you are at sea, move towards the coast. This information is certain. This warning holds for 22 more hours.

proof: [['m3.wave'], ['m3.valid']] · verifier: PASS


## gaja_like

Decision: **red**, action `return_now`, confidence `high`


**ta**: அபாயம்! புயல் எச்சரிக்கை உள்ளது, உங்களுக்கு கிழக்கு திசையில். காற்று மணிக்கு 100 கி.மீ. வேகத்தில் வீசும், சில நேரம் 120 கி.மீ. வரை. அலை உயரம் 5 மீட்டர் வரை இருக்கும். உடனே அருகிலுள்ள துறைமுகத்துக்குத் திரும்புங்கள். இந்தத் தகவல் உறுதியானது. இந்த எச்சரிக்கை இன்னும் 22 மணி நேரம் அமலில் இருக்கும்.

proof: [['m4.dir'], ['m4.wind', 'm4.gust'], ['m4.wave'], ['m4.valid']] · verifier: PASS


**en**: Danger! There is a cyclone warning, to your east. Wind will blow at 100 km per hour, gusting to 120. Waves will be up to 5 metres high. Return to the nearest harbour now. This information is certain. This warning holds for 22 more hours.

proof: [['m4.dir'], ['m4.wind', 'm4.gust'], ['m4.wave'], ['m4.valid']] · verifier: PASS


## michaung_like

Decision: **red**, action `return_now`, confidence `high`


**ta**: அபாயம்! புயல் எச்சரிக்கை உள்ளது, உங்களுக்கு வடகிழக்கு திசையில். காற்று மணிக்கு 90 கி.மீ. வேகத்தில் வீசும், சில நேரம் 110 கி.மீ. வரை. அலை உயரம் 4.5 மீட்டர் வரை இருக்கும். உடனே அருகிலுள்ள துறைமுகத்துக்குத் திரும்புங்கள். இந்தத் தகவல் உறுதியானது. இந்த எச்சரிக்கை இன்னும் 22 மணி நேரம் அமலில் இருக்கும்.

proof: [['m5.dir'], ['m5.wind', 'm5.gust'], ['m5.wave'], ['m5.valid']] · verifier: PASS


**en**: Danger! There is a cyclone warning, to your northeast. Wind will blow at 90 km per hour, gusting to 110. Waves will be up to 4.5 metres high. Return to the nearest harbour now. This information is certain. This warning holds for 22 more hours.

proof: [['m5.dir'], ['m5.wind', 'm5.gust'], ['m5.wave'], ['m5.valid']] · verifier: PASS


## fengal_like

Decision: **red**, action `return_now`, confidence `high`


**ta**: அபாயம்! புயல் எச்சரிக்கை உள்ளது, உங்களுக்கு வடக்கு திசையில். காற்று மணிக்கு 70 கி.மீ. வேகத்தில் வீசும், சில நேரம் 90 கி.மீ. வரை. அலை உயரம் 3.5 மீட்டர் வரை இருக்கும். உடனே அருகிலுள்ள துறைமுகத்துக்குத் திரும்புங்கள். இந்தத் தகவல் உறுதியானது. இந்த எச்சரிக்கை இன்னும் 22 மணி நேரம் அமலில் இருக்கும்.

proof: [['m6.dir'], ['m6.wind', 'm6.gust'], ['m6.wave'], ['m6.valid']] · verifier: PASS


**en**: Danger! There is a cyclone warning, to your north. Wind will blow at 70 km per hour, gusting to 90. Waves will be up to 3.5 metres high. Return to the nearest harbour now. This information is certain. This warning holds for 22 more hours.

proof: [['m6.dir'], ['m6.wind', 'm6.gust'], ['m6.wave'], ['m6.valid']] · verifier: PASS


## conflicting_wave_alerts

Decision: **red**, action `return_now`, confidence `low`, conflict


**ta**: அபாயம்! அலை உயரம் 3.8 மீட்டர் வரை இருக்கும். உடனே அருகிலுள்ள துறைமுகத்துக்குத் திரும்புங்கள். இரண்டு செய்திகள் ஒன்றுக்கொன்று முரண்படுகின்றன. பாதுகாப்புக்காகவே இந்த அறிவுரை. இதை உறுதியாகச் சொல்ல முடியவில்லை. இந்த எச்சரிக்கை இன்னும் 22 மணி நேரம் அமலில் இருக்கும்.

proof: [['m7.wave'], ['m7.valid']] · verifier: PASS


**en**: Danger! Waves will be up to 3.8 metres high. Return to the nearest harbour now. Two messages disagree. This advice is given for safety. This cannot be said with certainty. This warning holds for 22 more hours.

proof: [['m7.wave'], ['m7.valid']] · verifier: PASS


## all_clear_vs_warning

Decision: **red**, action `return_now`, confidence `low`, conflict


**ta**: அபாயம்! புயல் எச்சரிக்கை உள்ளது, உங்களுக்கு கிழக்கு திசையில். காற்று மணிக்கு 90 கி.மீ. வேகத்தில் வீசும், சில நேரம் 110 கி.மீ. வரை. அலை உயரம் 4 மீட்டர் வரை இருக்கும். உடனே அருகிலுள்ள துறைமுகத்துக்குத் திரும்புங்கள். இரண்டு செய்திகள் ஒன்றுக்கொன்று முரண்படுகின்றன. பாதுகாப்புக்காகவே இந்த அறிவுரை. இதை உறுதியாகச் சொல்ல முடியவில்லை. இந்த எச்சரிக்கை இன்னும் 22 மணி நேரம் அமலில் இருக்கும்.

proof: [['m10.dir'], ['m10.wind', 'm10.gust'], ['m10.wave'], ['m10.valid']] · verifier: PASS


**en**: Danger! There is a cyclone warning, to your east. Wind will blow at 90 km per hour, gusting to 110. Waves will be up to 4 metres high. Return to the nearest harbour now. Two messages disagree. This advice is given for safety. This cannot be said with certainty. This warning holds for 22 more hours.

proof: [['m10.dir'], ['m10.wind', 'm10.gust'], ['m10.wave'], ['m10.valid']] · verifier: PASS


## expired_warning_no_update

Decision: **orange**, action `do_not_venture`, confidence `low`, stale


**ta**: எச்சரிக்கை! கடலுக்குச் செல்ல வேண்டாம். கடலில் இருந்தால் கரையை நோக்கி வாருங்கள். புதிய தகவல் இல்லை. பாதுகாப்புக்காகவே இந்த அறிவுரை. இதை உறுதியாகச் சொல்ல முடியவில்லை.

proof: [] · verifier: PASS


**en**: Warning! Do not go to sea. If you are at sea, move towards the coast. There is no fresh information. This advice is given for safety. This cannot be said with certainty.

proof: [] · verifier: PASS


## low_probability_squall

Decision: **orange**, action `do_not_venture`, confidence `low`


**ta**: எச்சரிக்கை! காற்று மணிக்கு 50 கி.மீ. வேகத்தில் வீசும், சில நேரம் 62 கி.மீ. வரை. கடலுக்குச் செல்ல வேண்டாம். கடலில் இருந்தால் கரையை நோக்கி வாருங்கள். இதை உறுதியாகச் சொல்ல முடியவில்லை. இந்த எச்சரிக்கை இன்னும் 22 மணி நேரம் அமலில் இருக்கும்.

proof: [['m13.wind', 'm13.gust'], ['m13.valid']] · verifier: PASS


**en**: Warning! Wind will blow at 50 km per hour, gusting to 62. Do not go to sea. If you are at sea, move towards the coast. This cannot be said with certainty. This warning holds for 22 more hours.

proof: [['m13.wind', 'm13.gust'], ['m13.valid']] · verifier: PASS
