A New Interpretation of Information Rate
reproduced with permission of AT&T
J. L. Kelly, jr.
By
(Manuscript received March 21, 1956)
If the input symbols to a communication channel represent the outcomes of a
chanceeventonwhichbetsareavailableatoddsconsistentwiththeirprobabilities
(i.e., \fair" odds), a gambler can use the knowledge given him by the received
symbols to cause his money to grow exponentially. The maximum exponential
rate of growth of the gambler’s capital is equal to the rate of transmission of
information over the channel. This result is generalized to include the case of
arbitrary odds.
Thus we flnd a situation in which the transmission rate is signiflcant even
thoughnocodingiscontemplated. Previouslythisquantitywasgivensigniflcance
only by a theorem of Shannon’s which asserted that, with suitable encoding,
binarydigitscouldbetransmittedoverthechannelatthisratewithanarbitrarily
small probability of error.
introduction
Shannondeflnestherateoftransmissionoveranoisycommunicationchannel
in terms of various probabilities.1 This deflnition is given signiflcance by a
theorem which asserts that binary digits may be encoded and transmitted over
thechannelatthisratewitharbitrarilysmallprobabilityoferror. Manyworkers
in the fleld of communication theory have felt a desire to attach signiflcance to
the rate of transmission in cases where no coding was contemplated. Some
have even proceeded on the assumption that such a signiflcance did, in fact,
exist. For example, in systems where no coding was desirable or even possible
(such as radar), detectors have been designed by the criterion of maximum
transmission rate or, what is the same thing, minimum equivocation. Without
further analysis such a procedure is unjustifled.
Theproblemthenremainsofattachingavaluemeasuretoacommunication
1C.E. Shannon, A Mathematical Theory of Communication, B.S.T.J., 27, pp. 379-423,
623-656,Oct.,1948.
917

| 918 |     |     | the bell | system | technical |     | journal, | july | 1956 |
| --- | --- | --- | -------- | ------ | --------- | --- | -------- | ---- | ---- |
system in which errors are being made at a non-negligible rate, i.e., where
optimumcodingisnotbeingused. Initsmostgeneralformulationthisproblem
seems to have but one solution. A cost function must be deflned on pairs of
symbols which tells how bad it is to receive a certain symbol when a specifled
signal is transmitted. Furthermore, this cost function must be such that its
expected value has signiflcance, i.e., a system must be preferable to another if
its average cost is less. The utility theory of Von Neumann2 shows us one way
to obtain such a cost function. Generally this cost function would depend on
things external to the system and not on the probabilities which describe the
system,sothatitsaveragevaluecouldnotbeidentifledwiththerateasdeflned
by Shannon.
| The cost | function | approach | is, | of course, | not limited |     | to studies | of commu- |     |
| -------- | -------- | -------- | --- | ---------- | ----------- | --- | ---------- | --------- | --- |
nication systems, but can actually be used to analyze nearly any branch of
human endeavor. The author believes that it is too general to shed any light
on the speciflc problems of communication theory. The distinguishing feature
of a communication system is that the ultimate receiver (thought of here as a
person) is in a position to proflt from any knowledge of the input symbols or
even from a better estimate of their probabilities. A cost function, if it is sup-
posed to apply to a communication system, must somehow re(cid:176)ect this feature.
The point here is that an arbitrary combination of a statistical transducer (i.e.,
a channel) and a cost function does not necessarily constitute a communication
system. Infact(notknowingtheexactdeflnitionofacommunicationsystemon
which the above statements are tacitly based) the author would not know how
to test such an arbitrary combination to see if it were a communication system.
| What | can be | done, however, | is  | to take | some real-life | situation |     | which | seems |
| ---- | ------ | -------------- | --- | ------- | -------------- | --------- | --- | ----- | ----- |
to possess the essential features of a communication problem, and to analyze
it without the introduction of an arbitrary cost function. The situation which
will be chosen here is one in which a gambler uses knowledge of the received
symbols of a communication channel in order to make profltable bets on the
| transmitted | symbols. |                 |      |         |       |     |         |          |     |
| ----------- | -------- | --------------- | ---- | ------- | ----- | --- | ------- | -------- | --- |
| the gambler | with     | a private       | wire |         |       |     |         |          |     |
| Let us      | consider | a communication |      | channel | which | is  | used to | transmit | the |
resultsofachancesituationbeforethoseresultsbecomecommonknowledge,so
that a gambler may still place bets at the original odds. Consider flrst the case
| of a noiseless | binary | channel,         | which  | might | be        |          |           |           |     |
| -------------- | ------ | ---------------- | ------ | ----- | --------- | -------- | --------- | --------- | --- |
| 2Von Neumann   |        | and Morgenstein, | Theory | of    | Games and | Economic | Behavior, | Princeton |     |
Univ. Press,2ndEdition,1947.

| a new | interpretation |     | of information |     | rate |     |     | 919 |
| ----- | -------------- | --- | -------------- | --- | ---- | --- | --- | --- |
used, for example, to transmit the results of a series of baseball games between
two equally matched teams. The gambler could obtain even money bets even
though he already knew the result of each game. The amount of money he
could make would depend only on how much he chose to bet. How much would
he bet? Probably all he had since he would win with certainty. In this case
his capital would grow exponentially and after N bets he would have 2N times
his original bankroll. This exponential growth of capital is not uncommon in
economics. Infact,ifthebinarydigitsintheabovechannelwerearrivingatthe
rateofoneperweek,thesequenceofbetswouldhavethevalueofaninvestment
paying 100 per cent interest per week compounded weekly. We will make use
of a quantity G called the exponential rate of growth of the gambler’s capital,
where
|     |     |     |     |     | 1 V |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
N
|     |     |     | G=  | lim  | log |     |     |     |
| --- | --- | --- | --- | ---- | --- | --- | --- | --- |
|     |     |     |     | N!1N | V   |     |     |     |
0
where V is the gambler’s capital after N bets, V is his starting capital, and
|               | N   |             |      |              | 0             |       |                  |     |
| ------------- | --- | ----------- | ---- | ------------ | ------------- | ----- | ---------------- | --- |
| the logarithm | is  | to the base | two. | In the       | above example | G=1.  |                  |     |
| Consider      | the | case now    | of a | noisy binary | channel,      | where | each transmitted |     |
symbol has probability, p, of error and q of correct transmission. Now the
gambler could still bet his entire capital each time, and, in fact, this would
|     |     |     |     |     | hV i; |     |     |     |
| --- | --- | --- | --- | --- | ----- | --- | --- | --- |
maximize the expected value of his capital, which in this case would be
N
given by
hV i=(2q)NV
|     |     |     |     | N   | 0   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
Thiswouldbelittlecomfort,however,sincewhenNwaslargehewouldprobably
be broke and, in fact, would be broke with probability one if he continued
indeflnitely. Let us, instead, assume that he bets a fraction, ‘, of his capital
| each time. | Then |     |     |     |     |     |     |     |
| ---------- | ---- | --- | --- | --- | --- | --- | --- | --- |
=(1+‘)W(1¡‘)LV
|         |             |                     | V N       |         | 0             |             |                    |     |
| ------- | ----------- | ------------------- | --------- | ------- | ------------- | ----------- | ------------------ | --- |
| where W | and L       | are the             | number    | of wins | and losses in | the         | N bets. Then       |     |
|         |             |                     | •         |         |               | ‚           |                    |     |
|         |             |                     | W         |         | L             |             |                    |     |
|         | G =         | lim                 | log(1+‘)+ |         | log(1¡‘)      |             |                    |     |
|         |             | N!1                 | N         |         | N             |             |                    |     |
|         | =           | qlog(1+‘)+plog(1¡‘) |           |         | with          | probability | one                |     |
| Let     | us maximize | G with              | respect   | to ‘P.  | The maximum   |             | value with respect | to  |
Pthe Y of a quantity of the form Z = X logY , subject to the constraint
| i     |             |     |         |     | i i |     |     |     |
| ----- | ----------- | --- | ------- | --- | --- | --- | --- | --- |
| Y =Y, | is obtained | by  | putting |     |     |     |     |     |
i
Y
|     |     |     |     | Y i = | X i ; |     |     |     |
| --- | --- | --- | --- | ----- | ----- | --- | --- | --- |
X

| 920 |     |     | the bell | system | technical | journal, |     | july | 1956 |
| --- | --- | --- | -------- | ------ | --------- | -------- | --- | ---- | ---- |
P
where X = X . This may be shown directly from the convexity of the
i
logarithm.
| Thus | we put |     |     |     |     |     |     |     |     |
| ---- | ------ | --- | --- | --- | --- | --- | --- | --- | --- |
(1+‘)=2q
(1¡‘)=2p
and
|     |     |     | G max =1+p | logp | +q  | logq |     |     |     |
| --- | --- | --- | ---------- | ---- | --- | ---- | --- | --- | --- |
=R
| which is | the rate | of transmission | as  | deflned | by Shannon. |     |     |     |     |
| -------- | -------- | --------------- | --- | ------- | ----------- | --- | --- | --- | --- |
Onemightstillarguethatthegamblershouldbetallhismoney(make‘=1)
inordertomaximizehisexpectedwinafterNtimes. Itissurelytruethatifthe
gameweretobestoppedafterNbetstheanswertothisquestionwoulddepend
ontherelativevalues(tothegambler)ofbeingbrokeorpossessingafortune. If
wecomparethefatesoftwogamblers,however,playinganonterminatinggame,
theonewhichusesthevalue‘foundabovewill,withprobabilityone,eventually
get ahead and stay ahead of one using any other ‘. At any rate, we will assume
| that the    | gambler | will always | bet so | as to | maximize | G.  |     |     |     |
| ----------- | ------- | ----------- | ------ | ----- | -------- | --- | --- | --- | --- |
| the general | case    |             |        |       |          |     |     |     |     |
Letusnowconsiderthecaseinwhichthechannelhasseveralinputsymbols,
notnecessarilyequallylikely,whichrepresenttheoutcomeofchanceevents. We
| will use | the following | notation: |                 |     |        |             |      |     |     |
| -------- | ------------- | --------- | --------------- | --- | ------ | ----------- | ---- | --- | --- |
| p(s) the | probability   | that      | the transmitted |     | symbol | is the s’th | one. |     |     |
p(r=s) the conditional probability that the received symbol is the r’th on the
| hypothesis |     | that the | transmitted | symbol | is  | the s’th one. |     |     |     |
| ---------- | --- | -------- | ----------- | ------ | --- | ------------- | --- | --- | --- |
p(s;r) the joint probability of the s’th transmitted and r’th received symbol.
| q(r) received | symbol | probability. |     |     |     |     |     |     |     |
| ------------- | ------ | ------------ | --- | --- | --- | --- | --- | --- | --- |
q(s=r) conditional probability of transmitted symbol on hypothesis of received
symbol.
| fi s the | odds paid | on         | the occurrence | of  | the s’th     | transmitted | symbol,    |      | i.e., fi s |
| -------- | --------- | ---------- | -------------- | --- | ------------ | ----------- | ---------- | ---- | ---------- |
| is the   | number    | of dollars | returned       | for | a one-dollar | bet         | (including | that | one        |
dollar).
a(s=r) the fraction of the gambler’s capital that he decides to bet on the oc-
| currence | of  | the s’th | transmitted | symbol | after | observing | the | r’th received |     |
| -------- | --- | -------- | ----------- | ------ | ----- | --------- | --- | ------------- | --- |
symbol.

| a new    | interpretation |                | of        | information | rate         |           |         | 921     |
| -------- | -------------- | -------------- | --------- | ----------- | ------------ | --------- | ------- | ------- |
| Only     | the case       | of independent |           | transmitted | symbols      | and noise | will be | consid- |
| ered. We | will           | consider       | flrst the | case of     | \fair" odds, | i.e.,     |         |         |
1
|     |     |     |     | fi = |     |     |     |     |
| --- | --- | --- | --- | ---- | --- | --- | --- | --- |
s p(s)
In any sort of parimutuel betting there is a tendency for the odds to be fair
(ignoringthe\tracktake"). Toseethisflrstnotethatifthereisno\tracktake"
X
1
=1
fi
s
| since all | the money | collected |     | is paid out | to the winner. | Next note | that | if  |
| --------- | --------- | --------- | --- | ----------- | -------------- | --------- | ---- | --- |
1
|     |     |     |     | fi > |     |     |     |     |
| --- | --- | --- | --- | ---- | --- | --- | --- | --- |
s p(s)
sth
| for some | s a | bettor could | insure | a proflt | by making | repeated bets | on  | the |
| -------- | --- | ------------ | ------ | -------- | --------- | ------------- | --- | --- |
outcome. Theextrabettingwhichwouldresultwouldlowerfi . Thesamefeed-
s
back mechanism probably takes place in more complicated betting situations,
| such as | stock | market  | speculation. |             |      |     |     |     |
| ------- | ----- | ------- | ------------ | ----------- | ---- | --- | --- | --- |
| There   | is no | loss in | generality   | in assuming | that |     |     |     |
X
a(s=r)=1
s
i.e., the gambler bets his total capital regardless of the received symbol. Since
X
1
=1
fi
s
| he can | efiectively | hold | back money | by  | placing canceling | bets. Now |     |     |
| ------ | ----------- | ---- | ---------- | --- | ----------------- | --------- | --- | --- |
Y
]WsrV
|     |     |     | V N | = [a(s=r)fi | s   | 0   |     |     |
| --- | --- | --- | --- | ----------- | --- | --- | --- | --- |
r;s
where W is the number of times that the transmitted symbol is s and the
sr
| received | symbol | is r. |     |     |     |     |     |     |
| -------- | ------ | ----- | --- | --- | --- | --- | --- | --- |
X
V
|     |     |     |     | log n | = W | logfi a(s=r) |     |     |
| --- | --- | --- | --- | ----- | --- | ------------ | --- | --- |
|     |     |     |     |       | sr  | s            |     |     |
V o
rs
|     |     |     |     |     | X   |     |     | (1) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
1 V
|     |     | G=  | lim | log N = | p(s;r)logfi | a(s=r) |     |     |
| --- | --- | --- | --- | ------- | ----------- | ------ | --- | --- |
s
|     |     |     | N!1N | V 0 |     |     |     |     |
| --- | --- | --- | ---- | --- | --- | --- | --- | --- |
rs
| with probability |     | one. | Since |     |     |     |     |     |
| ---------------- | --- | ---- | ----- | --- | --- | --- | --- | --- |
1
|     |     |     |     | fi = |     |     |     |     |
| --- | --- | --- | --- | ---- | --- | --- | --- | --- |
s
p(s)

922 the bell system technical journal, july 1956
here
X
a(s=r)
G= p(s;r)log
p(s)
Xrs
= p(s;r)loga(s=r)+H(X)
rs
where H(X) is the source rate as deflned by Shannon. The flrst term is maxi-
mized by putting
p(s;r) p(s;r)
a(s=r)= P = =q(s=r)
p(k;r) q(r)
k
Then G = H(X)¡H(X=Y), which is the rate of transmission deflned by
max
Shannon.
when the odds are not fair
Consider the case where there is no track take, i.e.,
X
1
=1
fi
s
but where fi is not necessarily
s
1
p(s)
P
Itisstillpermissibletoset a(s=r)=1sincethegamblercanefiectivelyhold
s
back any amount of money by betting it in proportion to the 1=fi . Equation
s
(1) now can be written
X X
G= p(s;r)loga(s=r)+ p(s)logfi :
s
rs s
G is still maximized by placing a(s=r)=q(s=r) and
X
G = ¡H(X=Y)+ p(s)logfi
max s
s
= H(fi)¡H(X=Y)
where
X
H(fi) = p(s)logfi
s
s
Several interesting facts emerge here
(a) In this case G is maximized as before by putting a(s=r)=q(s=r). That
is, the gambler ignores the posted odds in placing his bets!

| a new     | interpretation |         | of  | information |               | rate |     | 923 |
| --------- | -------------- | ------- | --- | ----------- | ------------- | ---- | --- | --- |
| (b) Since | the            | minimum |     | value of    | H(fi) subject | to   |     |     |
X
1
=1
fi
s
s
obtains when
1
fi s =
p(s)
| and H(X)=H(fi), |     | any | deviation |     | from fair | odds helps the gambler. |     |     |
| --------------- | --- | --- | --------- | --- | --------- | ----------------------- | --- | --- |
H(fi)¡H(X)
| (c) Since | the | gambler’s |     | exponential | gain | would be | if  | he had |
| --------- | --- | --------- | --- | ----------- | ---- | -------- | --- | ------ |
no inside information, we can interpret R = H(X)¡H(X=Y) as the increase
of G due to the communication channel. When there is no channel, i.e.,
max
| H(X=Y)=H(X), |     | G   | is  | minimized | (at | zero) by setting |     |     |
| ------------ | --- | --- | --- | --------- | --- | ---------------- | --- | --- |
max
1
fi =
s
p
s
| This gives | further | meaning     |           | to the concept |               | \fair odds."         |     |        |
| ---------- | ------- | ----------- | --------- | -------------- | ------------- | -------------------- | --- | ------ |
| when there |         | is a \track |           | take"          |               |                      |     |        |
| In the     | case    | there is    | a \trPack | take"          | the situation | is more complicated. |     | It can |
no longer be assumed that a(s=r)=1. The gambler cannPot make canceling
s
1¡
bets since he loses a percentage to the track. Let b r = a(s=r), i.e., the
s
fraction not bet when the received symbol is the rth one. Then the quantity to
| be maximized |     | is  |     |     |     |     |     |     |
| ------------ | --- | --- | --- | --- | --- | --- | --- | --- |
X
|     |     |     | G=  | p(s;r)log[b |     | +fi a(s=r)], |     | (2) |
| --- | --- | --- | --- | ----------- | --- | ------------ | --- | --- |
r s
rs
| subject | to the | constraints |     |     |     |     |     |     |
| ------- | ------ | ----------- | --- | --- | --- | --- | --- | --- |
X
|     |     |     |     | b + | a(s=r)=1: |     |     |     |
| --- | --- | --- | --- | --- | --------- | --- | --- | --- |
r
s
Inmaximizing(2)itissu–cienttomaximizethetermsinvolvingaparticular
value of r and to do this separately for each value of r since both in (2) and in
the associated constraints, terms involving difierent r’s are independent. That
| is, we must | maximize |     | terms | of the | type |     |     |     |
| ----------- | -------- | --- | ----- | ------ | ---- | --- | --- | --- |
X
|     |     | G   | r =q(r) | q(s=r)log[b |     | r +fi s a(s=r)] |     |     |
| --- | --- | --- | ------- | ----------- | --- | --------------- | --- | --- |
s
| subject | to the | constraint |     |     |     |     |     |     |
| ------- | ------ | ---------- | --- | --- | --- | --- | --- | --- |
X
|     |     |     |     | b + | a(s=r)=1 |     |     |     |
| --- | --- | --- | --- | --- | -------- | --- | --- | --- |
r
s

| 924         |      |       | the         | bell system | technical | journal, | july   | 1956      |
| ----------- | ---- | ----- | ----------- | ----------- | --------- | -------- | ------ | --------- |
| Actually,   | each | of    | these terms | is the      | same form | as that  | of the | gambler’s |
| exponential | gain | where | there is    | no channel  |           |          |        |           |
X
|     |     |     | G=  | p(s)log[b+fi | s a(s)]: |     |     | (3) |
| --- | --- | --- | --- | ------------ | -------- | --- | --- | --- |
s
Wewillmaximize(3)andinterprettheresultseitherasatypicalterminthe
generalproblemorasthetotalexponentialgaininthecaseofnocommunication
channel. Let us designate by ‚ the set of indices, s, for which a(s)>0, and by
‚0
| the set | for which | a(s)=0. | Now      | at the | desired | maximum |     |     |
| ------- | --------- | ------- | -------- | ------ | ------- | ------- | --- | --- |
|         |           | @G      |          | p(s)fi |         |         |     |     |
|         |           |         | =        | s      | loge=k  | fors†‚  |     |     |
|         |           | @a(s)   | b+a(s)fi |        |         |         |     |     |
s
X
|     |     | @G  |     | p(s)     |        |     |     |     |
| --- | --- | --- | --- | -------- | ------ | --- | --- | --- |
|     |     |     | =   |          | loge=k |     |     |     |
|     |     | @b  |     | b+a(s)fi |        |     |     |     |
s
s
|         |                | @G    | p(s)fi        |          |     |        | 0   |     |
| ------- | -------------- | ----- | ------------- | -------- | --- | ------ | --- | --- |
|         |                |       | =             | s loge5k |     | fors†‚ |     |     |
|         |                | @a(s) |               | b        |     |        |     |     |
| where k | is a constant. |       | The equations | yield    |     |        |     |     |
1¡p
|     |     |     |            | k =loge, | b= 1¡(cid:190) |     |     |     |
| --- | --- | --- | ---------- | -------- | -------------- | --- | --- | --- |
|     |     |     | a(s)=p(s)¡ | b        |                |     |     |     |
fors†‚
fi
s
|          | P   |                 | P       |        |                  |       |     |     |
| -------- | --- | --------------- | ------- | ------ | ---------------- | ----- | --- | --- |
| where p= |     | p(s), (cid:190) | = (1=fi | ), and | the inequalities | yield |     |     |
|          | ‚   |                 | ‚       | s      |                  |       |     |     |
1¡p
fors†‚0
|     |     |     | p(s)fi s | 5b= |     |     |     |     |
| --- | --- | --- | -------- | --- | --- | --- | --- | --- |
1¡(cid:190)
| We will | see | that the | conditions |     |     |     |     |     |
| ------- | --- | -------- | ---------- | --- | --- | --- | --- | --- |
(cid:190) <1
1¡p
|     |     |     | p(s)fi s | >   | fors†‚ |     |     |     |
| --- | --- | --- | -------- | --- | ------ | --- | --- | --- |
1¡(cid:190)
1¡p
0
|     |     |     | p(s)fi s | 5   | fors†‚ |     |     |     |
| --- | --- | --- | -------- | --- | ------ | --- | --- | --- |
1¡(cid:190)
| completely | determine |         | ‚.      |           |     |     |     |     |
| ---------- | --------- | ------- | ------- | --------- | --- | --- | --- | --- |
| If we      | permute   | indices | so that |           |     |     |     |     |
|            |           |         | p(s)fi  | =p(s+1)fi |     |     |     |     |
|            |           |         |         | s         | s+1 |     |     |     |

a new interpretation of information rate 925
then ‚ must consist of all s 5 t where t is a positive integer or zero. Consider
how the fraction
1¡p
F = t
t 1¡(cid:190)
t
varies with t, where
Xt Xt
1
p = p(s), (cid:190) = ; F =1
t t 0
fi
s
1 1
Now if p(1)fi < 1, F increases with t until (cid:190) = 1. In this case t = 0 satisfles
1 t t
the desired conditions and ‚ is empty. If p(1)fi > 1 F decreases with t until
1 t
p(t+1)fi <F or (cid:190) =1. If the former occurs, i.e., p(t+1)fi <F , then
t+1 t t t+1 t
F >F and the fraction increases until (cid:190) =1. In any case the desired value
t+1 t t
of t is the one which gives F its minimum positive value, or if there is more
t
thanonesuchvalueoft,thesmallest. Themaximizingprocessmaybesummed
up as follows:
(a) Permute indices so that p(s)fi =p(s+1)fi
s s+1
(b) Set b equal to the minimum positive value of
1¡p Xt Xt 1
t where p = p(s), (cid:190) =
1¡(cid:190) t t fi
t s
1 1
(c) Set a(s)=p(s)¡b=fi or zero, whichever is larger. (The a(s) will sum to
s
1¡b.)
The desired maximum G will then be
Xt 1¡p
G = p(s)logp(s)fi +(1¡p )log t
max s t 1¡(cid:190)
t
1
where t is the smallest index which gives
1¡p
t
1¡(cid:190)
t
its minimum positive value.
It should be noted that if p(s)fi < 1 for all s no bets are placed, but if
s
the largest p(s)fi >1 some bets might be made for which p(s)fi <1, i.e., the
s s
expected gain is negative. This violates the criterion of the classical gambler
who never bets on such an event.
conclusion
The gambler introduced here follows an essentially difierent criterion from
the classical gambler. At every bet he maximizes the expected value of the
logarithm of his capital. The reason has nothing to do with

| 926 |     |     | the | bell system | technical | journal, | july | 1956 |
| --- | --- | --- | --- | ----------- | --------- | -------- | ---- | ---- |
the value function which he attached to his money, but merely with the fact
that it is the logarithm which is additive in repeated bets and to which the
lawoflargenumbersapplies. Supposethesituationweredifierent; forexample,
suppose the gambler’s wife allowed him to bet one dollar each week but not to
reinvesthiswinnings. Heshouldthenmaximizehisexpectation(expectedvalue
of capital) on each bet. He would bet all his available capital (one dollar) on
the event yielding the highest expectation. With probability one he would get
| ahead of  | anyone | dividing | his money | difierently. |            |               |         |      |
| --------- | ------ | -------- | --------- | ------------ | ---------- | ------------- | ------- | ---- |
| It should | be     | noted    | that we   | have only    | shown that | our gambler’s | capital | will |
surpass, with probability one, that of any gambler apportioning his money dif-
ferentlyfromoursbutstillinaflxedwayforeachreceivedsymbol,independent
oftimeorpastevents. Theoremsremaintobeprovedshowinginwhatsense, if
any, our strategy is superior to others involving a(s=r) which are not constant.
| Although | the | model | adopted | here is | drawn from | the real-life | situation | of  |
| -------- | --- | ----- | ------- | ------- | ---------- | ------------- | --------- | --- |
gambling it is possible that it could apply to certain other economic situations.
The essential requirements for the validity of the theory are the possibility of
reinvestment of proflts and the ability to control or vary the amount of money
invested or bet in difierent categories. The \channel" of the theory might cor-
respond to a real communication channel or simply to the totality of inside
| information                                        | available |     | to the investor. |     |     |                        |     |     |
| -------------------------------------------------- | --------- | --- | ---------------- | --- | --- | ---------------------- | --- | --- |
| Letussummarizebrie(cid:176)ytheresultsofthispaper. |           |     |                  |     |     | Ifagamblerplacesbetson |     |     |
the input symbol to a communication channel and bets his money in the same
proportion each time a particular symbol is received, his capital will grow (or
shrink)exponentially. Iftheoddsareconsistentwiththeprobabilitiesofoccur-
renceofthetransmittedsymbols(i.e.,equaltotheirreciprocals),themaximum
valueofthisexponentialrateofgrowthwillbeequaltotherateoftransmission
of information. If the odds are not fair, i.e., not consistent with the transmit-
tedsymbolprobabilitiesbutconsistentwithsomeothersetofprobabilities, the
maximum exponential rate of growth will be larger than it would have been
with no channel by an amount equal to the rate of transmission of information.
In case there is a \track take" similar results are obtained, but the formulae
involved are more complex and have less direct information theoretic interpre-
tations.
acknowledgments
| I am            | indebted | to      | R. E. Graham | and | C. E. Shannon | for their | assistance | in  |
| --------------- | -------- | ------- | ------------ | --- | ------------- | --------- | ---------- | --- |
| the preparation |          | of this | paper.       |     |               |           |            |     |
