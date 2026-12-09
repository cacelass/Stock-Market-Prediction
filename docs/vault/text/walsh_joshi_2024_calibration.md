Graphical Abstract
Machinelearningforsportsbetting: shouldmodelselectionbebasedonaccuracyorcalibration?
ConorWalsh,AlokJoshi
4202
beF
1
]GL.sc[
4v12060.3032:viXra

Highlights
Machinelearningforsportsbetting: shouldmodelselectionbebasedonaccuracyorcalibration?
ConorWalsh,AlokJoshi
| • Model calibration | is more | important | than accuracy | for |
| ------------------- | ------- | --------- | ------------- | --- |
sportsbetting
| • Sports bettors | can increase | their wealth | by a third | over a |
| ---------------- | ------------ | ------------ | ---------- | ------ |
singleseason
•
Kellybettingonlyworkswithawell-calibratedmodel

Machine learning for sports betting: should model selection be based on accuracy or
calibration?
ConorWalsha,,AlokJoshia
aDepartmentofComputerScience,UniversityofBath,Somerset,UK
Abstract
Sportsbetting’srecentfederallegalisationintheUSAcoincideswiththegoldenageofmachinelearning. Ifbettorscanleverage
datatoreliablypredicttheprobabilityofanoutcome,theycanrecognisewhenthebookmaker’soddsareintheirfavour. Assports
betting is a multi-billion dollar industry in the USA alone, identifying such opportunities could be extremely lucrative. Many
researchers have applied machine learning to the sports outcome prediction problem, generally using accuracy to evaluate the
performance of predictive models. We hypothesise that for the sports betting problem, model calibration is more important than
accuracy.Totestthishypothesis,wetrainmodelsonNBAdataoverseveralseasonsandrunbettingexperimentsonasingleseason,
usingpublishedodds. Weshowthatusingcalibration,ratherthanaccuracy,asthebasisformodelselectionleadstogreaterreturns,
|     |     |     |     | +34.69% |     |     |     |     | (+36.93% |     | +5.56%). |     |     |     |
| --- | --- | --- | --- | ------- | --- | --- | --- | --- | -------- | --- | -------- | --- | --- | --- |
on average (return on investment of versus -35.17%) and in the best case versus These findings
suggestthatforsportsbetting(oranyprobabilisticdecision-makingproblem),calibrationisamoreimportantmetricthanaccuracy.
Sportsbettorswhowishtoincreaseprofitsshouldthereforeselecttheirpredictivemodelbasedoncalibration,ratherthanaccuracy.
Keywords: Decisiontheory,Machinelearning,Uncertainty,Calibration,SportsBetting
1. Introduction thetrueprobabilities,wehypothesisethatcalibrationisamore
appropriatemetricthanaccuracyforthesportsbettingproblem,
| Sports | betting | in the | US is conservatively |     | estimated | to be a |          |              |     |           |                 |     |        |          |
| ------ | ------- | ------ | -------------------- | --- | --------- | ------- | -------- | ------------ | --- | --------- | --------------- | --- | ------ | -------- |
|        |         |        |                      |     |           |         | and that | basing model |     | selection | on calibration, |     | rather | than ac- |
$150 billion industry legalsportsbetting (2022). As a result of curacy,leadstogreaterprofitgeneration.
| the worldwide | interest |     | in US sports, | an  | abundance | of data is |     |     |     |     |     |     |     |     |
| ------------- | -------- | --- | ------------- | --- | --------- | ---------- | --- | --- | --- | --- | --- | --- | --- | --- |
publicly available. Much research has been done on the use The simplest way to test this hypothesis is to consider the
|            |          |      |            |         |             |     | moststraightforwardformofawager–themoneylinebet. |     |     |     |     |     |     | To  |
| ---------- | -------- | ---- | ---------- | ------- | ----------- | --- | ------------------------------------------------ | --- | --- | --- | --- | --- | --- | --- |
| of machine | learning | (ML) | for sports | outcome | prediction. | The |                                                  |     |     |     |     |     |     |     |
successofthisresearchhasturnedthisdataintoaninvaluable winamoneylinebet, thebettormustpredictthewinnerofthe
|                                          |     |            |          |     |                  |              | gameHuba´cˇeketal.(2019). |     |      | Ifthebettorcorrectlypredictsthe |       |            |        |       |
| ---------------------------------------- | --- | ---------- | -------- | --- | ---------------- | ------------ | ------------------------- | --- | ---- | ------------------------------- | ----- | ---------- | ------ | ----- |
| commodityforsportsbettorsaroundtheworld. |     |            |          |     |                  | Ifabettorcan |                           |     |      |                                 |       |            |        |       |
|                                          |     |            |          |     |                  |              | winner, they              | win | back | the wager                       | (also | called the | stake) | along |
| leverage data                            | to  | accurately | estimate | the | true probability | of a         |                           |     |      |                                 |       |            |        |       |
sporting outcome, they can identify a bookmaker’s mispricing withtheprofit,otherwise,theylosethewagertothebookmaker
|     |     |     |     |     |     |     | Huba´cˇek | et al. (2019). |     | The profit | is a | predetermined |     | quantity |
| --- | --- | --- | --- | --- | --- | --- | --------- | -------------- | --- | ---------- | ---- | ------------- | --- | -------- |
ofthisoutcome-andwhetherornotthereisanopportunityto
makeaprofit.Thedevelopmentofaproficientpredictivemodel thatcorrespondstotheodds. Decimaloddsdisplaythetotalre-
couldthereforeproveextremelylucrative. turn(stakeplusprofit)thatawagerofasingleunitcouldyield
|     |     |     |     |     |     |     | Cortis (2015, | 2016). | Taking | the | inverse | of the | odds results | in  |
| --- | --- | --- | --- | --- | --- | --- | ------------- | ------ | ------ | --- | ------- | ------ | ------------ | --- |
TheNationalBasketballAssociation(NBA)inNorthAmer-
icaistheworld’spremierbasketballleague. Thispaperfocuses theimpliedprobabilityoftheoutcomeoccurringCortis(2015,
|                                                      |     |             |         |          |         |           | 2016). Let                  | us assume |             | that π represents        |     | the bookmaker’s |     | im-   |
| ---------------------------------------------------- | --- | ----------- | ------- | -------- | ------- | --------- | --------------------------- | --------- | ----------- | ------------------------ | --- | --------------- | --- | ----- |
| onthedevelopmentofadata-drivenbettingsysteminthecase |     |             |         |          |         |           |                             |           |             | i                        |     |                 |     |       |
|                                                      |     |             |         |          |         |           | pliedprobabilityofoutcomei. |           |             | Thentheoddsaregivenas1/π |     |                 |     | .     |
| oftheNBA.MLforsportsoutcomepredictionhasbeenwidely   |     |             |         |          |         |           |                             |           |             |                          |     |                 |     | i     |
| studied, however                                     |     | very little | of this | research | extends | to sports |                             |           |             |                          |     |                 |     |       |
|                                                      |     |             |         |          |         |           | For fair                    | odds,     | the implied | probability              |     | represents      | the | book- |
betting. In the bulk of this work, ML models are evaluated maker’s estimate of the probability of that outcome occurring
| onaccuracyachieved. |     | Accuracyisasuitablemodelevaluation |     |     |     |     |           |                |     |              |     |          |       |          |
| ------------------- | --- | ---------------------------------- | --- | --- | --- | --- | --------- | -------------- | --- | ------------ | --- | -------- | ----- | -------- |
|                     |     |                                    |     |     |     |     | Huba´cˇek | et al. (2019). |     | In practice, | the | odds are | never | fair, as |
metric for the sports outcome prediction problem, as the goal the bookmaker wants to ensure they make a profit Wheatcroft
is to correctly predict the winning team Bunker and Thabtah (2020). The odds deviate from the ’fair price’ by the book-
(2019). Howeverthisisnotnecessarilytrueforthesportsbet- Thisistheabsolutedifferencebetween1and
maker’smargin.
tingproblem,wherethegoalistoestimatethetrueprobability the sum of the implied probabilities, and can be viewed as a
ofthesportingoutcometoidentifyandprofitfromanymispric-
commissionchargedtobettorsbythebookmakerHuba´cˇeketal.
ingoftheoddsofferedonthisoutcome.
Ascalibrationisused (2019). Unsurprisingly,eachpossibleoutcomeofacoinflipis
to estimate how close a model’s predicted probabilities are to equallylikely,sothefairoddsforeachoutcomeshouldbe2.0.
offer
|     |     |     |     |     |     |     | A bookmaker | might         |       | odds | of 1.90           | for each | so the | sum of  |
| --- | --- | --- | --- | --- | --- | --- | ----------- | ------------- | ----- | ---- | ----------------- | -------- | ------ | ------- |
|     |     |     |     |     |     |     | implied     | probabilities | would | be   | (1/1.90)+(1/1.90) |          | ≈      | 1.0526, |
Emailaddresses:conorwalsh206@gmail.com(ConorWalsh),
aj2151@bath.ac.uk(AlokJoshi) whichsuggeststhatthebookmakerhasfactoredinamarginof
PreprintsubmittedtoMachineLearningwithApplications February2,2024

approximately 5%. When the true probability of an outcome while the bookmaker collects the margin. If the bookmaker
occurring is greater than the probability implied by the book- doesn’tgetthisrighttheyriskhavingtoreachintotheirownre-
maker’sodds,theexpectedvalueofthebetispositive. Wede- servestocompensatethewinners. Asecondapproachinvolves
finesuchabetasavaluebetEdwards(1955). Valuebetsarise thebookmakerbeingabletosystematicallyoutperformbettors
whenthebookmakermispricestheodds. Tospotsuchopportu- ingameoutcomeprediction. Thisallowsthebookmakertoset
nities, bettorscancomparetheirmodel’spredictedprobability the’correct’price. Whilethemoneywageredisnotequalised
tothebookmaker’sodds. Wefollowthisapproachandimple- on any given game, this approach sees the bookmaker profit
mentandevaluatebettingsystemswhichaimtoidentifyvalue off the margin on average over the course of the season Levitt
betsandcapitaliseonthem. Wemeasurethesuccessofasys- (2004). To increase profits, the bookmaker may combine the
tembythereturnoninvestment(ROI)achievedoverthecourse previoustwoapproachesandsetthe’wrong’priceonpurpose
ofanNBAseason. toexploitbettorpreferences. However, iftheoddsdeviatetoo
Thepredictivemodelisperhapsthemostimportantpartofa muchfromthetrueprice,shrewdbettorsawareofthe’correct’
sportsbettingsystem,andtherearemanyalgorithmsavailable price can capitalise on this, and make a profit Levitt (2004).
to bettors Zdravevski and Kulakov (2010); Cao (2012); Zim- Levittfoundthatbookmakersgenerallyfocusonoutperforming
mermannetal.(2013);AlonsoandBabac(2022);Chengetal. the average bettor in outcome forecasting Levitt (2004). This
(2016);Tran(2016);Paietal.(2017).Prominentexamplesused leaves bettors with an opportunity to generate positive returns
inresearchincludesupportvectormachines(SVM),logisticre- iftheycanidentifywhenthebookmaker’spriceiswrong.
gression (LR), Naive-Bayes, K-nearest neighbours (kNN), de- In order to identify value bets, bettors must first possess a
cision trees and neural networks Hamadani (2006); Miljkovic´ reliable predictive model. As the aim of sports outcome pre-
et al. (2010); Loeffelholz et al. (2009). Although many pre- dictionistopredicttheoutcomeofasportingeventgivenafi-
dictive algorithms have already been explored, there has still nitesetofpossibilities,itisusuallyaddressedasaclassification
beenadistinctlackofexplorationofmodelevaluationmetrics. problem Horvat and Job (2020). To quantify the performance
In the vast majority of this research, models have been evalu- ofclassifiersinsuchsettings,accuracyisgenerallyusedasthe
atedbasedonaccuracyalone.Asaccuracymaynotbethemost model evaluation metric, where accuracy refers to the propor-
appropriatemetricforthesportsbettingproblem,thelackofal- tion of correctly classified data Horvat and Job (2020); Yang
ternativemetricstoevaluatemodelperformanceisakeygapin andShami(2020). Intheirwork,BunkerandThabtahdeemed
theliterature.Ourhypothesis,thatcalibrationisamoresuitable thisappropriate,noting’classificationaccuracyisareasonable
metric in this setting, addresses this gap in the literature. We measureofevaluation’forthesportsoutcomepredictionprob-
therefore design competing betting systems, basing model se- lemBunkerandThabtah(2019).Manydifferentclassifiershave
lectiononaccuracyinonesystem,andcalibrationintheother. beenusedtoaddressthisproblemwithneuralnetworksamong
Comparingthereturnsachievedbyeachbettingsystem,wecan themostwidelyusedHorvatandJob(2020). Otherclassifiers
determine whether using accuracy or calibration as the basis commonlyusedforthesportsoutcomepredictionproblemin-
for model selection leads to greater profit generation. One of clude SVM and kNN, both of which are widespread in base-
the interesting findings of our work is that, on average, and in ballforecastingZhang(2000);HorvatandJob(2020). Whenit
thebestcasescenario,selectingthepredictivemodelbasedon comestodesigningarobustsportspredictionmodel,otherkey
calibration,ratherthanaccuracy,leadstogreaterprofits. considerationsonemusttakeintoaccountincludethefeatures
Theremainderofthispaperisorganisedasfollows. Related to use, as well as methods of evaluating the model’s perfor-
worksarediscussedinsection2. section3involvesastatement mance. A common approach for model evaluation is chrono-
ofthecentralhypothesisofthepaperandexploresthereasons logical data segmentation, i.e. using a training set made up
behindtheauthors’arrivalatthishypothesis. section4laysout of seasons prior to those in the evaluation set Horvat and Job
the design of an experiment to test this hypothesis. section 5 (2020, 2019). For sports prediction, it is critically important
covers the novel feature engineering carried out ahead of the to preserve the chronological order of the training data. This
predictive modelling, which is covered in section 6. section is done to ensure that upcoming matches are predicted based
7 discusses the betting experiments and the algorithm used to on data from past matches only. As cross-validation usually
conductthebettingsimulationsindetail.Insection8,resultsof involves shuffling the order of the instances, it is not recom-
theexperimentsareexamined. Finally,section9discussesthe mended in the sports prediction setting Bunker and Thabtah
implicationsofourfindingsandconcludesthepaper. (2019); Horvat and Job (2020). In general, feature selection
and feature extraction are also employed to reduce the dimen-
sionality and complexity of the classification problem Horvat
2. RelatedWork
andJob(2020).
While analysing data from the National Football League Much of this work has focused on basketball, likely due
(NFL) to understand bettor and bookmaker strategies, Levitt to the abundance of publicly available data Sports-Reference-
andcolleaguesidentifiedvariousapproachesusedbybookmak- LLC (2022); NBA (2023); databasketball (2023); basketball-
erstogenerateprofitsLevitt(2004).Thefirstapproachrelieson geek (2023). Researchers have made efforts to identify the
thebookmaker’sabilitytoanticipatethepricewhichequalises most important features and best-performing classifiers. No-
the quantity of money wagered on each side of the bet Levitt tably,Ivankovicfoundthemostimportantfeaturestobe,inor-
(2004). Ifdonesuccessfully,theloserscompensatethewinners der of diminishing importance, defensive rebounds, two-point
2

offensive
and three-point shots, steals, turnovers, rebounds, givenoutcome
| free-throw | shots, | blocks | and assists |     | Ivankovic´ | et  | al. (2010). |     |     |     |     |     |     |     |
| ---------- | ------ | ------ | ----------- | --- | ---------- | --- | ----------- | --- | --- | --- | --- | --- | --- | --- |
In terms of identifying the best performing classifiers, Cao • pistheprobabilityofthegivenoutcomeoccurring
| and colleagues               | trained | several  |     | models        | on NBA | data  | from the  |                |        |               |          |      |          |        |
| ---------------------------- | ------- | -------- | --- | ------------- | ------ | ----- | --------- | -------------- | ------ | ------------- | -------- | ---- | -------- | ------ |
|                              |         |          |     |               |        |       |           | • b represents |        | the potential | winnings | on a | wager of | 1 unit |
| 2005/2006-2009/2010          |         | seasons, |     | and evaluated |        | these | models on |                |        |               |          |      |          |        |
| the2010/2011seasonCao(2012). |         |          |     |               |        |       |           | i.e.           | odds−1 |               |          |      |          |        |
Inthisstudy,LRwasfound
| to be the | best-performing |     | model | with | an accuracy |     | of 69.97%, |     |     |     |     |     |     |     |
| --------- | --------------- | --- | ----- | ---- | ----------- | --- | ---------- | --- | --- | --- | --- | --- | --- | --- |
• qistheprobabilityofthegivenoutcomenotoccurring,i.e.
outperformingmulti-layerperceptron(MLP)andSVMmodels
q=1−pDotan(2020)
| (which      | achieved     | accuracies | of     | 68% and | 67.7%, | respectively) |       |     |     |     |     |     |     |     |
| ----------- | ------------ | ---------- | ------ | ------- | ------ | ------------- | ----- | --- | --- | --- | --- | --- | --- | --- |
| Cao (2012). | In contrast, |            | Torres | found   | an     | MLP model     | to be |     |     |     |     |     |     |     |
Despitethecriterion’sreputationastheoptimalstrategyfor
superior to LR in the same setting, with accuracies of 68.44% resourceallocationonasetofgamblesrepeatedovertime,re-
and 67.98%, respectively Torres and Hu (2013). In a separate lyingonit todecidebetsizehas certainlimitationsHsiehand
| study, Lin | et al discovered |     | that | a team’s | win/loss |     | record is a |                |     |                                          |     |     |     |     |
| ---------- | ---------------- | --- | ---- | -------- | -------- | --- | ----------- | -------------- | --- | ---------------------------------------- | --- | --- | --- | --- |
|            |                  |     |      |          |          |     |             | Barmish(2015). |     | Forinstance,thecriterionoftensuggestswa- |     |     |     |     |
crucial predictor of victory Lin et al. (2014). Leveraging the geringaverylargeproportionoftheoverallbankrollonasingle
| impressive | predictive | capability |     | of neural | networks, |     | Huba´cˇek |     |     |     |     |     |     |     |
| ---------- | ---------- | ---------- | --- | --------- | --------- | --- | --------- | --- | --- | --- | --- | --- | --- | --- |
game,whichisarecipefordisasterinarealmasunpredictable
and colleagues constructed a neural network that used a con- astheworldofsport. TheKellystrategyinthisformtherefore
volutional layer to summarise player-level features into team- leadstoalmostsureruinHsiehandBarmish(2015).Incontrast,
| level features. | By  | considering |     | only | high-confidence |     | predic- |                                                       |     |     |     |     |     |      |
| --------------- | --- | ----------- | --- | ---- | --------------- | --- | ------- | ----------------------------------------------------- | --- | --- | --- | --- | --- | ---- |
|                 |     |             |     |      |                 |     |         | thefractionalKellyisalessriskyvariationofthestrategy. |     |     |     |     |     | This |
tions,thisclassifierachievedanaccuracyof84.35%,compared variationusesthesameformula,butherek representsthepro-
toanaccuracyof80%achievedbyaneuralnetworkthatonly
|                         |     |     |                                  |     |     |     |     | portionofafractionoftheoverallbankroll. |     |       |            | Thus,implement- |         |        |
| ----------------------- | --- | --- | -------------------------------- | --- | --- | --- | --- | --------------------------------------- | --- | ----- | ---------- | --------------- | ------- | ------ |
| usedteam-levelfeatures. |     |     | Despitethesuccessresearchershave |     |     |     |     |                                         |     |       |            |                 |         |        |
|                         |     |     |                                  |     |     |     |     | ing the quarter-Kelly                   |     | would | mean for k | = 0.4,          | instead | of wa- |
achieved,practicalimplementationofsuchforecastingsystems gering40%oftheirbankroll,thebettorwagers10%. Recently,
posesseverallimitations,aspointedoutbyGangulyandFrank,
DotanillustratedtheutilityofthefractionalkellyinNBAbet-
including (i) lack of context, (ii) no measure of uncertainty of tingmarkets. Notably,inabettingsimulationspanningasingle
| thepredictionand(iii)lackofbenchmarkdatasetstocompare |     |       |         |         |     |        |         |         | ’5th       |          |        |        |         |      |
| ----------------------------------------------------- | --- | ----- | ------- | ------- | --- | ------ | ------- | ------- | ---------- | -------- | ------ | ------ | ------- | ---- |
|                                                       |     |       |         |         |     |        |         | season, | the Kelly’ | strategy | earned | an ROI | of over | 98%, |
| results Ganguly                                       | and | Frank | (2018). | Another |     | common | limita- |         |            |          |        |        |         |      |
whileitsfull-KellycounterpartcrashedtozeroDotan(2020).
tionisthatmanypredictivemodelsdonottakein-gameevents Excludingaccuracy,thelackofmetricsusedtoevaluatethe
| into account. | Events | such | as the | early | injury | of a | star player |     |     |     |     |     |     |     |
| ------------- | ------ | ---- | ------ | ----- | ------ | ---- | ----------- | --- | --- | --- | --- | --- | --- | --- |
performanceofsportspredictionmodelsisanoticeablegapin
canhaveasignificantinfluenceontheoutcomeofagameHor- theliteratureHorvatandJob(2020). Whileitmaybesuitable
| vat and                           | Job (2020). | Despite | this | limitation, |                       | we focus | on pre- |                  |         |            |          |          |        |          |
| --------------------------------- | ----------- | ------- | ---- | ----------- | --------------------- | -------- | ------- | ---------------- | ------- | ---------- | -------- | -------- | ------ | -------- |
|                                   |             |         |      |             |                       |          |         | for the sports   | outcome | prediction | problem, | accuracy |        | alone is |
| gamebettingbasedontheclosingodds. |             |         |      |             | Naturally,considering |          |         |                  |         |            |          |          |        |          |
|                                   |             |         |      |             |                       |          |         | not a sufficient | model   | evaluation | metric   | for the  | sports | betting  |
in-game events would require the ability to process streaming problem. Tocompensateforthis, Huba´cˇekandcolleaguesde-
| data, whereas | generating |     | predictions |     | for pre-game |     | betting can |          |               |     |                      |     |          |       |
| ------------- | ---------- | --- | ----------- | --- | ------------ | --- | ----------- | -------- | ------------- | --- | -------------------- | --- | -------- | ----- |
|               |            |     |             |     |              |     |             | signed a | loss function | to  | penalise correlation |     | with the | book- |
be done using batch processing, and resources for batch pro- maker’s odds Huba´cˇek et al. (2019). One of the key findings
| cessing | are much | more | readily | available | to  | the average | bettor |     |     |     |     |     |     |     |
| ------- | -------- | ---- | ------- | --------- | --- | ----------- | ------ | --- | --- | --- | --- | --- | --- | --- |
oftheirworkwasthattrainingmodelsunderthislossresulted
PfandzelterandBermbach(2019).
|     |     |     |     |     |     |     |     | in greater | profits | than optimising | for accuracy |     | Huba´cˇek | et al. |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | ------- | --------------- | ------------ | --- | --------- | ------ |
For a gambler seeking to maximise profits over a series of (2019).Further,ithasbeenobservedthatahighlyaccuratepre-
successivebets(withtheopportunitytoreinvestthewinnings),
|     |     |     |     |     |     |     |     | dictive model | is useless | as  | long as it coincides |     | with the | book- |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------- | ---------- | --- | -------------------- | --- | -------- | ----- |
thesizeofeachbetcanbedeterminedusingtheKellycriterion maker’smodelHuba´cˇeketal.(2019).
| Kelly Jr | (2011). | The criterion |     | identifies | the | optimal | bet size |     |     |     |     |     |     |     |
| -------- | ------- | ------------- | --- | ---------- | --- | ------- | -------- | --- | --- | --- | --- | --- | --- | --- |
Combiningthesefindingswiththeaforementionedgapinthe
bymaximisingtheexpectedvalueofthelogarithmicgrowthof
literatureleadstothecentralhypothesisofthispaper,whichis
wealth Hsieh and Barmish (2015). While its origins lie in the discussedinthenextsection.
| analysis | of long-distance |     | telephone | signal | noise, | the | equation |     |     |     |     |     |     |     |
| -------- | ---------------- | --- | --------- | ------ | ------ | --- | -------- | --- | --- | --- | --- | --- | --- | --- |
hasfoundwidespreadapplicationacrossmanydomainsDotan
(2020); Rotando and Thorp (1992); Thorp (2008, 1975); Bar- 3. CentralHypothesis
| nett (2010). | Sports | bettors | can | use this | criterion |     | to calculate |     |     |     |     |     |     |     |
| ------------ | ------ | ------- | --- | -------- | --------- | --- | ------------ | --- | --- | --- | --- | --- | --- | --- |
optimal bet size as a proportion of overall bankroll Jacot and Thepurposeofasportsbettingmodelistopredicttheprob-
Mochkovitch (2023). They simply require the bookmaker’s ability of victory for each team in a given game, so that these
|           |                 |     |            |           |     |          |         | probabilities | can | be compared | to the bookmaker’s |     | odds | to de- |
| --------- | --------------- | --- | ---------- | --------- | --- | -------- | ------- | ------------- | --- | ----------- | ------------------ | --- | ---- | ------ |
| odds, and | the probability |     | of victory | according |     | to their | predic- |               |     |             |                    |     |      |        |
offer.
tivemodel. Mathematically,theKellycriterioncanbedefined termine if a value bet is on The model may also play a
asshownin(1): roleindecidinghowmuchtobet, e.g. ifthebettormakesuse
|     |     |     |     |     |     |     |     | oftheKellycriteriontodecidebetsize. |     |     | Therefore,forabetting |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------------------------------- | --- | --- | --------------------- | --- | --- | --- |
pb−q
|     |     |     | k=  |     |     |     |     | systemtobesuccessful,itiscriticallyimportantthattheprob- |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | -------------------------------------------------------- | --- | --- | --- | --- | --- | --- |
(1)
b ability of victory generated by the model is close to the true
where: probabilityofvictory. Thisnotion,thattheprobabilityaclassi-
fierassignstoaneventshouldreflectthetruefrequencyofthat
•
kistheproportionofthebettor’sbankrolltowageronthe event,relatestotheconceptofcalibrationKumaretal.(2019).
3

Incontrasttocalibration, thefundamentalproblemwithaccu- class, andforeachprediction, ignorescalibrationwithrespect
racyinthissettingisthatitdoesnottakeintoaccountthedis- to the K − 1 other classes Nixon et al. (2019). While the
tancebetweenthepredictedprobabilityofvictoryandthetrue classwise-ECEovercomesthis,aconcerninglimitationstillex-
probability of victory. Accuracy simply measures the propor- ists - one can obtain almost perfectly calibrated probabilities
tionofcorrectlyclassifieddata. Insteadofaccuracy,wedesire bypredictingtheoverallclassdistributionforallinstancesKull
ametricthatprovidesanindicationofthedistancebetweenthe etal.(2019). Toavoidthisscenario,weimposeaconstrainton
predictedprobabilitiesandthetrueprobabilities. modelpredictions-werequireatleast80%ofthebins(thatthe
To discuss calibration formally, let us consider the problem predictedprobabilitiesaregroupedinto)tobenon-empty. This
of multiclass classification. Suppose we have input X ∈ X ensuresthatthedistributionofpredictionsisnottoohighlycon-
and label Y ∈ Y = {1,...,K} which are random variables with centratedaroundthemean.
groundtruthjointdistributionπ(X,Y) = π(Y|X)π(X). Thenour Having introduced the concept of calibration, we arrive at
classifier is of the form f(X) = (Yˆ,Pˆ), where Yˆ is the pre- thecentralhypothesisofthispaper-forthesportsbettingprob-
dicted label and Pˆ is the probability associated with the pre- lem, it is more important for a classifier to be well-calibrated
diction. Theprobabilisticclassifierissaidtobewell-calibrated thanhighlyaccurate. Therefore,basingmodelselectiononcal-
if,amongtestinstancesassignedapredictedprobabilityvector ibration, rather than accuracy, should allow for greater profit
Pˆ,theclassdistributionis(approximately)distributedasPˆ Kull generation. Wedesignanexperimenttotestthishypothesis,as
etal.(2019). Perfectcalibrationoccursif discussedinthenextsection.
P(Yˆ =Y|Pˆ = p)= p,∀p∈[0,1] (2)
4. ExperimentDesign
with reference to the probability over the joint distribution
A data-driven sports betting system that selects its predic-
Guoetal.(2017).
tive model on the basis of calibration should generate greater
Many methods have been proposed to measure calibration.
profitsthananidenticalsystemthatselectsitsmodelbasedon
We use the classwise expected calibration error (classwise-
accuracy. This is the idea at the core of this paper. To test
ECE), as this variation overcomes some of the limitations of
this notion, we design an experiment in which two sports bet-
theoriginalECEKulletal.(2019). Tocalculatetheclasswise-
tingsystemscompete,onebasingmodelselectiononaccuracy,
ECE, the interval [0,1] is split into M bins of equal length so
the other on calibration. In this experiment, the model selec-
that the mth bin is the interval [m−1, m). For a given class k,
M M tion paradigm extends beyond selection of the optimal learn-
each prediction in the set is grouped into the bin its proba-
ingalgorithm,toincludefeatureselectionandselectionofop-
bility lies within, i.e. we associate Pˆ (x) with the jth bin if
k timal hyperparameter values, due to the significant contribu-
Pˆ (x) ∈ [j−1, j). Let B represent the jth bin for predicted
k M M j,k tionstheseprocessesmaketomodelperformanceBinderetal.
probabilitiesrelatingtoclassk. Theclasswise-ECEisdefined
(2020). We begin with a set of candidate learning algorithms
asshownin(3):
(logistic regression, random forest, support vector machines,
multi-layer perceptron). Next, we construct a predictive mod-
1(cid:88)k (cid:88)m |B | elling pipeline (see Fig. 1) that carries out feature selection
classwise−ECE = j,i |y(B )−p¯ (B )| (3) and hyperparameter-optimisation, prior to selecting the best-
k n i j,i i j,i
i=1 j=1 performingmodel. Thispipelineconsistsoftwobranches,one
thatevaluatesperformancebased onaccuracy, theotherbased
where k is the number of classes in the problem, m is the
oncalibration. Alongtheaccuracybranchweaimtomaximise
numberofbinsused,nisthesizeofthedataset,|B |isthesize
j,i accuracy,andalongthecalibrationbranchweaimtominimise
ofthebin(numberofclassipredictionsassociatedwiththe j
th theclasswise-ECE(using20bins).Finally,themodelsareeval-
bin),y(B )istheactualrateofoccurrenceofclassiinB and
i j,i j,i uated on a test set to select the best-performing model under
p¯ (B )denotestheaverageprobabilityofclassipredictionsin
i j,i eachmetric.Thefinaloutputofthepipelineconsistsofamodel
B Kulletal.(2019). Thiserrorisboundedbetween0and1,
j,i fromeachbranch-themostaccuratemodelfromtheaccuracy
andcan bethought ofas thepercentage bywhich themodel’s
branch,andthemostwell-calibratedmodelfromthecalibration
predictedprobabilitydeviatesfromthetrueprobability,onav-
branch.
erage. Wenotethatforbinaryclassification,classwisecalibra-
tion is equivalent to class-specific calibration focusing on the
positive class, since the predicted probability of the negative
classisdeterminedbythepredictedprobabilityofthepositive
classPosoccoandBonnefoy(2021). Wecanequivalentlystate
thatclassi’scontributiontotheclasswise-ECEisequalforboth
classes in the binary case (due to symmetry), and so we can
simply calculate the error for just the positive class, as this is
equivalenttotheaverageerrorofthetwoclasses.
Oneofthelimitationsoftheoriginalexpectedcalibrationer-
ror is that it focuses only on the probability of the most likely
4

Figure1: PredictiveModellingPipeline: Twobranchesofthepipelinearepresented. Thefirstbranchemploysmodelselection(includingfeatureselectionand
hyperparameteroptimisation)usingaccuracyastheevaluationcriterion,priortoselectingthemostaccuratemodel. Thesecondbranchemploysmodelselection
basedoncalibration,selectingthemostwell-calibratedmodel. ThesebranchestakeNBAdataandasetofcandidatelearningalgorithmsasinputs. Theoutputof
eachbranchistheoptimalpredictivemodelunderthegivenmetric.HerethebluecylindersrepresentMLprocessesandtheyellowrectanglesrepresentinputsand
outputsoftheseprocesses.
The two final models are used to generate predictions for profitgeneration?Toanswerthis,weexaminetheROIachieved
each game in an NBA season. We then implement separate by each betting system, to determine whether or not basing
bettingsystemsforeachsetofpredictions. Typically,abetting modelselectiononcalibrationleadstogreaterprofits.
systemhastwocomponents: astrategyandarule. Acrucial,preliminarystepoftheexperimentisfeatureengi-
| •   |     |     |     | neering. |
| --- | --- | --- | --- | -------- |
Thebettingstrategydecideswhetherornottoplaceabet
•
ThebettingruledecidesthesizeofthebetDotan(2020)
| For each game,                                     | these decisions | are made      | by comparing  | the   |
| -------------------------------------------------- | --------------- | ------------- | ------------- | ----- |
| model’spredictedprobabilitiestothebookmaker’sodds. |                 |               |               | Ulti- |
| mately, the betting                                | systems         | are evaluated | by their ROI, | where |
theROIisthepercentagechangeinthebettor’sinitialbankroll
bytheendoftheseason.
| This experiment                          | is designed | to answer | the following   | ques- |
| ---------------------------------------- | ----------- | --------- | --------------- | ----- |
| tion: inadata-drivensportsbettingsystem, |             |           | doesmodelselec- |       |
tionbasedoncalibration,ratherthanaccuracy,allowforgreater
5

Figure2:BettingSimulationPipeline:Twobranchesofthepipelinearepresented.Thefirstbranchrepresentsthesimulationforabettorusingapredictivemodel
selectedonthebasisofaccuracy,whilethesecondbranchrepresentsthesimulationforabettorusingapredictivemodelselectedonthebasisofcalibration.These
branchestakeasinputsasetofpredictions,thebookmaker’soddsandtheresultsofeachgameinthegivenNBAseason.Foragivencombinationofstrategyand
rule,theoutputofeachbranchisthereturnoninvestmentachievedbythebettor.ThemeaningofeachshapeandcolourisgiveninthecaptionofFig.1.
5. FeatureEngineering ineachparticularaspectofthesport,astheserelativefiguresare
lesspronetoshiftDuttaetal.(2017). Wethenperformfeature
NBAgamescannotendinadraw-inthecaseofatie,suc- extractionbytakingthedifferenceofthehomeandawayteams’
cessiveovertimeperiodsareplayeduntilthereisawinner.This ’averageout-performancevalues’foreachboxscorestatistic,to
makes predicting the outcome of NBA games a binary classi- reducethedimensionalityofthedata. Todemonstratethecon-
ficationproblemwheretheaimistopredictthewinningteam. structionofsuchfeatures,weprovideahypotheticalcalculation
Many researchers have successfully applied supervised learn- usingsyntheticdatainthesupplementarydocument(seeTables
ingtothisproblem,largelyconstructingtheirfeaturesusingbox 4and5).
scorestatistics.Acomprehensivelistofbasicandadvancedbox
scorestatisticsisprovidedinthesupplementarydocument(see Interestingly,Linandcolleaguesfoundthatboxscorestatis-
Tables1and2). ticsalonemaynotprovideenoughinformationforaccuratepre-
A common approach to construction of the feature set is to diction,andconcludedthatusingateam’swin/lossrecordcan
useboxscorestatisticsaveragedovertheseasontodateaspre- improveaccuracyLinetal.(2014). Therefore, weincludean-
dictor variables for each game (e.g. average blocks per game) otherfeatureinourmodel-eachteam’sregularseasonwinning
Huba´cˇeketal.(2019).Thisapproachconsidershowwellateam percentagefromthepreviousyear. Foreachgame,wetakethe
performs on average in a particular aspect of the sport. How- differencebetweenthehomeandawayteam’swinningpercent-
ever, considering absolute figures like this can leave the data agesfromthepreviousseason,anddenotethisfeature’Previous
prone to shift, as the characteristics of the league may change SeasonWinningPercentage’. Toensureeachpredictionissuf-
over time Dutta et al. (2017). Therefore, we average the dif- ficientlywell-informed, weexcludethefirst10gamesofeach
ferences in team-total box score statistics versus previous op- teamineachseasonfromthetraininginstances, andusethem
ponents over the season to date. This approach considers the only in the calculation of later games’ features Huba´cˇek et al.
amountbywhichateamoutperformstheiropponentonaverage (2019).
6

Ourfinalfeatureengineeringstepisfeaturestandardisation. sub-samplesofthedataset,beforefittingadecisiontreetoeach
Foreachfeature,thisinvolvessubtractingthemeananddivid- scikit learn (2022). To classify a sample, each tree evaluates
ingbythestandarddeviationsothatitisdistributedwithamean it individually, and the class which receives the most votes is
of0andstandarddeviationof1Labayenetal.(2020). Thisis selectedasthefinalclassificationresultSaloetal.(2019).
donetoensureallfeaturesareonthesamescale,asmodelsthat This is followed by the SVM algorithm. SVMs are super-
affected
are smooth functions of the input are by the scale of visedlearningmodelswhichcanbeusedforclassificationand
the input, and we do not want the range of a feature’s values regression Smola and Scho¨lkopf (2004). They work by parti-
to dictate the influence it has on the model Zheng and Casari tioning data points using hyperplanes as decision boundaries,
(2018). Generally, both the training and test set features are andoftenmapdataintohigher-dimensionalspacetomakethe
scaledusingthedistributionofthetrainingset. Thisapproach pointslinearlyseparableYangetal.(2018).
assumes these distributions are approximately equal. If this is Foradatasetofsizen,theobjectivefunctionisgivenby(6)
not the case (a phenomenon known as covariate shift), it may Zhangetal.(2003).
| yield inaccurate |     | results | Sugiyama | et  | al. (2007). | To  | detect co- |     |     |     |     |     |     |
| ---------------- | --- | ------- | -------- | --- | ----------- | --- | ---------- | --- | --- | --- | --- | --- | --- |
variate shift, we compare the distribution of each feature in a (cid:40) (cid:41)
1(cid:88)n
validation set to its distribution in an initial training set which L=argmin f(x)}+CwTw
|                                                |     |     |     |     |     |             |         |     |     |     | max{0,1−y |     | (6) |
| ---------------------------------------------- | --- | --- | --- | --- | --- | ----------- | ------- | --- | --- | --- | --------- | --- | --- |
|                                                |     |     |     |     |     |             |         |     | w   | n   | i         | i   |     |
| iscomposedoftheseasonspriortothevalidationset. |     |     |     |     |     |             | Ifthese |     |     | i=1 |           |     |     |
| arefoundtobedifferent,thefeatureisdropped.     |     |     |     |     |     | Totestiftwo |         |     |     |     |           |     |     |
samples are drawn from the same (unknown) distribution, the where w is a normalisation vector and C is a regularisation
|            |                    |     |     |      |         |       |          | hyperparameter. | f(x)isafunctionwhichmeasuresthesimilar- |     |     |     |     |
| ---------- | ------------------ | --- | --- | ---- | ------- | ----- | -------- | --------------- | --------------------------------------- | --- | --- | --- | --- |
| two-sample | Kolmogorov-Smirnov |     |     | test | is used | Pratt | and Gib- |                 |                                         |     |     |     |     |
bons(2012). Wecarryoutthesetestsatthe1%levelofsignif- itybetweentwopoints,knownasthekernel. Thisfunctioncan
icance, as strong evidence of covariate shift is necessary for a comeintheformofaradialbasisfunction(RBF),linearkernel,
polynomialkernel,orsigmoidkernel.
featuretobedropped.Allremainingfeaturesarethenstandard-
ised - using their own distribution for training sets, and using The final candidate is the MLP. This is a layered, feed-
forwardneuralnetworkwhereeachlayeriscomposedofnodes
| the distribution |     | across | all prior | seasons | for | validation, | test, or |     |     |     |     |     |     |
| ---------------- | --- | ------ | --------- | ------- | --- | ----------- | -------- | --- | --- | --- | --- | --- | --- |
betting simulation sets. With feature set constructed, we have witheachnodeconnectedtoeveryothernodeinthesubsequent
finalised the NBA data required by our predictive modelling layerDelashmitetal.(2005).
|     |     |     |     |     |     |     |     | Each of | these models | takes | NBA data | as input, | and returns |
| --- | --- | --- | --- | --- | --- | --- | --- | ------- | ------------ | ----- | -------- | --------- | ----------- |
pipeline. Thepipelineisdiscussedindetailinthenextsection.
|     |     |     |     |     |     |     |     | the predicted | probability     |     | of each team             | winning, | for a given  |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------- | --------------- | --- | ------------------------ | -------- | ------------ |
|     |     |     |     |     |     |     |     | game. To      | ensure reliable |     | predicted probabilities, |          | our features |
6. PredictiveModelling mustbewell-selected. Wediscussthefeatureselectionprocess
below.
| The      | final input | component    |     | of         | the predictive |     | modelling  |     |     |     |     |     |     |
| -------- | ----------- | ------------ | --- | ---------- | -------------- | --- | ---------- | --- | --- | --- | --- | --- | --- |
| pipeline | is the set  | of candidate |     | predictive | models.        |     | We explore |     |     |     |     |     |     |
6.2. FeatureSelection
theseprobabilisticclassifiersindetailbelow.
Featureselection(FS)referstothedetectionofrelevantfea-
turesandremovalofirrelevant,redundant,ornoisydataKumar
6.1. CandidatepredictiveModels
|     |     |     |     |     |     |     |     | and Minz | (2014). | Various | studies have | shown | the ability of |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ------- | ------- | ------------ | ----- | -------------- |
ThefirstcandidatepredictivemodelisLR.Supposewehave
|     |     |     |     |     |     |     |     | FS to minimise | the | dimensionality | of the | problem, | maximise |
| --- | --- | --- | --- | --- | --- | --- | --- | -------------- | --- | -------------- | ------ | -------- | -------- |
adatasetwithnsamplesD={(X
,y ),...,(X ,y )},whereeach theaccuracyofclassificationandpreventoverfittingWahetal.
|                        |     |     |       | 1 1    |                    | n n |     |                                            |     |     |     |     |           |
| ---------------------- | --- | --- | ----- | ------ | ------------------ | --- | --- | ------------------------------------------ | --- | --- | --- | --- | --------- |
| samplehasdfeaturesi.e. |     |     | X =(X | ,...,X | )andacorresponding |     |     |                                            |     |     |     |     |           |
|                        |     |     | i     | i1     | id                 |     |     | (2018);Lietal.(2017);KiraandRendell(1992). |     |     |     |     | Ofthemany |
response y i . Given input X i , LR gives the probability of the FS methods available, we make use of a filter method and a
samplebelongingtoclassCby(4). wrapper method in our pipeline. (i) Filter methods are those
usedtoevaluatetherelevanceoffeaturesthatareindependent
exp(Xβ)
P(Y =C|X)= f(Xβ)= i (4) of the learning algorithm, e.g. ranking of features based on
|     |     | i   | i   | i   | 1+exp(Xβ) |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- | --- | --- |
correlationwiththeresponsevariableKumarandMinz(2014).
i
whereβ = (β ,β ,...,β )arethemodelparameterstobees- (ii) Wrapper methods are those which evaluate candidate fea-
|     |     | 0 1 | d   |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
timated(withinterceptβ )Liangetal.(2013). turesubsets(underthegivenevaluationcriterion)usingalearn-
0
Thelog-likelihoodisshownin(5). ingalgorithm,andselectthebest-performingsubsetKumarand
Minz(2014).
|     |           |     |     |     |     |     |     | (i) Two | features | are considered | highly | correlated | if their |
| --- | --------- | --- | --- | --- | --- | --- | --- | ------- | -------- | -------------- | ------ | ---------- | -------- |
|     | (cid:88)n |     |     |     |     |     |     |         |          | coefficient    |        |            |          |
L(β|D)=− {ylog[f(Xβ)]+(1−Y)log[1− spearman correlation is greater than 0.7 Xiao et al.
|     |     |     |     |     |     | f(Xβ)]} | (5) |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | ------- | --- | --- | --- | --- | --- | --- | --- |
i i i i (2016).Foragivengroupofhighlycorrelatedfeatures,wecon-
i=1
|     |     |     |     |     |     |     |     | sider all except | the | feature | which is most | correlated | with the |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------------- | --- | ------- | ------------- | ---------- | -------- |
LRlearnsβthatminimisesthis. targettoberedundant,andsoremovethem. Thisinitialstepis
The next candidate is the random forest (RF) algorithm, an commontobothbranchesofthepredictivemodellingpipeline
ensemblelearningmethodwhichmakesuseofbaggingtocom- (see Fig. 1), as filter methods are generally considered a pre-
bine multiple decision trees (DT) Injadat et al. (2018). RF in- processingstepKotsiantisetal.(2006). Thefeaturesremaining
volves the use of bootstrapping to randomly generate various afterapplicationofthefiltermethodaredenotedassubsetA.
7

(ii) Next, a wrapper method is applied. Sequential forward For a specified predictive model, along with hyperparame-
selection (SFS) is used with LR as the learning algorithm and terstobeoptimised,thesearchspaceforeachhyperparameter,
completion of search as the stopping criterion. This is imple- trainingandvalidationdatatotrainandevaluatethemodel,and
mentedasaseparateprocessalongeachbranch, andforeach, anobjectivefunctiontobeminimised,thealgorithmidentifies
theinputtotheprocessisfeaturesubsetA.Forthecalibration the optimal set of hyperparameter values (and returns the cor-
branch,thefeaturesubsetunderwhichtheLRmodelachieves responding score on the validation data). Due to the element
the lowest classwise-ECE (fitted to an initial training set and of inherent randomness in this process, we run the algorithm
evaluatedonavalidationset)isconsideredtheoptimalfeature several times over different random seeds before selecting the
subsetforcalibrationandisdenotedassubsetB.Thissubsetof optimal set of hyperparameters. The full process is described
features is used for all further modelling along the calibration in the supplementary document. HPO is implemented sepa-
branch.Fortheaccuracybranch,thefeaturesubsetunderwhich rately along each branch of the predictive modelling pipeline
the highest accuracy is achieved is considered optimal and is (seeFig. 1). Forthecalibrationbranch,theobjectivefunction
denotedassubsetC.SubsetCisusedforallfurthermodelling istheclasswise-ECE,whilethenegativeofaccuracyisusedfor
alongtheaccuracybranch. theaccuracybranch. Thehyperparametersearchspaceforeach
Duetothelimitationoftheclasswise-ECEdiscussedinsec- modelisgiveninthesupplementarydocument(seeTable7).
tion3,weplaceaconstraintonmodelpredictions.Aftergroup-
ingpredictionsintothecorrespondingbins,welookatthedis- 6.4. ModelSelection
tributionoftheweightsofeachbin,wheretheweightofabin Thefinalstageofthepredictivemodellingpipelineismodel
refers to the proportion of predictions associated with it. We selection. We fit each model to an extended training set (con-
want to ensure the predictions (for a given class) are not con- sisting of the initial training data combined with the valida-
centratedinasmallnumberofbins. Topreventsuchscenarios, tion data) under the optimal feature set and hyperparameter
weimposethefollowingconstraintonmodelpredictions:ifthe values for the given branch, and generate predictions for the
distributionofbinweightsissuchthatlessthan80%ofthebins test set. We then evaluate these predictions under the given
are non-empty, we set the classwise-ECE to 1 (the maximum metric. Along the calibration branch, the candidate predictive
possible error). This is to ensure that we do not allow models modelthatachievesthelowestclasswise-ECEonthetestsetis
toachievealowclasswise-ECEbygeneratingpredictionsthat deemedtobethebestcalibration-drivenmodel. Alongtheac-
areapproximatelyequaltotheoverallclassdistributionforall curacybranch, themodelwhichachievesthehighestaccuracy
instances. Without imposing this constraint, we could mistak- on the test set is selected as the best accuracy-driven model.
enly identify a sub-optimal feature set as the optimal feature These two models are the final output of the predictive mod-
set. This constraint is also applied to model predictions dur- elling pipeline, and are used to generate predictions for each
ing the hyperparameter optimisation and model selection pro- gameinanNBAseason. Thesepredictions(combinedwiththe
cesses. Naturally,thisconstraintdoesnotapplytotheaccuracy bookmaker’sodds)aretheinputofourbettingexperiments,as
branch. detailedinthenextsection.
6.3. HyperparameterOptimisation 7. BettingExperiments
Modelperformanceissignificantlyinfluencedbythechoice Wefiteachmodelselectedbythepipelinetoafinaltraining
ofhyperparameters,andautomatingtheprocessofhyperparam- set, and generate predictions for a betting simulation set. The
eter tuning has become the focus of much research in recent finaltrainingsetcomprisestheextendedtrainingandtestsets,
years. Automatedhyperparameteroptimisation(HPO)hassev- and the betting simulation set consists of a single NBA sea-
eralimportantbenefits,includingreductionofhumaneffortre-
son(detailsofeachdatasetarediscussedinsection8). These
quired for applying ML, improvement in performance of ML twosetsofpredictionsareusedtoimplementcompetingbetting
models,andimprovementinreproducibilityandfairnessofre- systems,overthegivenseason.
search Hutter et al. (2019). Many optimisation problems are Wecarryoutthebettingsimulationforagivensystemasfol-
non-convexornon-differentiable,inwhichcasetraditionalop-
lows. Beginningwithaninitialbankrollof$10,000,weiterate
timisation techniques may result in a local rather than global througheachgameinthebettingsimulationsetinchronologi-
optimumLuo(2016). Popularamongthenon-traditionalopti- calorder,andforeach:
misationtechniquesthathavebeenusedforHPOproblemsisan
iterativealgorithmknownasbayesianoptimisation(BO)Snoek 1. For each team, we compare the model’s predicted prob-
et al. (2012). BO is considered more efficient than traditional ability of victory to the probability implied by the book-
HPOtechniqueslikerandomsearchorgridsearch,becausethe maker’sodds,todecidewhetherornottoplaceabet. This
algorithm decides which points in the hyperparameter search decisionisdeterminedbythebettingstrategy
space to evaluate based on previously-obtained results, rather 2. If the decision is to bet, we determine the stake by the
thanlettingtheuserspecifythepointsHazanetal.(2017). We bettingrule
implementaformofBOknownasBO-TPE,regardedasoneof 3. Wesubtractthestakefromthebankroll
themostsuitableHPOtechniquesforLR,RF,SVM,andMLP 4. Ifthebetissuccessful,weaddthestakeandthewinnings
classifiersYangandShami(2020). tothebankroll
8

| Both | strategy | and rule | are | crucial | elements | of  | the betting |     |     |     |     |     |     |     |
| ---- | -------- | -------- | --- | ------- | -------- | --- | ----------- | --- | --- | --- | --- | --- | --- | --- |
Table1:Bettingsimulationalgorithm
| system. | While | many | possibilities | could | be  | explored, | this is |     |     |     |     |     |     |     |
| ------- | ----- | ---- | ------------- | ----- | --- | --------- | ------- | --- | --- | --- | --- | --- | --- | --- |
Bankroll=$10,000
| outside | of the | scope of | this paper. |                 | Our goal | is to  | determine |     |     |     |     |     |     |     |
| ------- | ------ | -------- | ----------- | --------------- | -------- | ------ | --------- | --- | --- | --- | --- | --- | --- | --- |
| whether | basing | model    | selection   | on calibration, |          | rather | than ac-  |     |     |     |     |     |     |     |
Foreachgameinthedataset:
curacy,leadstogreaterreturns,andwedonotwantdifferences
P =Predictedprobabilityofvictoryforhometeam
h
inROIachievedbyeachsystemtobeattributedtootherfactors =Bookmaker’soddsforhometeamvictory
O h
| suchasstrategyused,etc. |     |     | Therefore,weuseonlythesimplest |     |     |     |     |     |     |     |     |     |     |     |
| ----------------------- | --- | --- | ------------------------------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
P =Predictedprobabilityofvictoryforawayteam
| possiblestrategyandrules. |     |     |     |     |     |     |     | a   |     |     |     |     |     |     |
| ------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
O =Bookmaker’soddsforawayteamvictory
a
7.1. Strategy
|     |     |     |     |     |     |     |     | IfP | >1/O : |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ------ | --- | --- | --- | --- | --- |
|     |     |     |     |     |     |     |     |     | h h    |     |     |     |     |     |
Weimplementthesimplestpossiblestrategy:betonallvalue =(P ×Bankroll−(1−P ))/Bankroll
|     |     |     |     |     |     |     |     |     | K h |     | h   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---- | --- | --- | --- | --- | --- |
b et s i de n ti fi e d b y t he m o d e l ( i .e . b e t if a t e am ’ s p r ed i c te d p ro b -  1/ 8 × K×Bankroll, i f R u l e = E i g h th -K e l l y
Stake=
ab i lit y o f v i c to ry i s gr ea t e r t h a n t h e p ro b a b ili t y i m p l ie d b y th e $
|                   |     |     |     |     |     |     |     |     | 1 00 ,                  |     |     | i f R u l e | = Fi x | e d B et t i n g |
| ----------------- | --- | --- | --- | --- | --- | --- | --- | --- | ----------------------- | --- | --- | ----------- | ------ | ---------------- |
| bookmaker’sodds). |     |     |     |     |     |     |     |     | Bankroll=Bankroll-Stake |     |     |             |        |                  |
Ifhometeamwins:
7.2. Rules
Winnings=(Stake×O
h )-Stake
We implement two simple rules. The first is fixed betting - Bankroll=Bankroll+Stake+Winnings
| eachtimewedecidetobet,wesetthestaketo$100. |     |     |     |     |     |     | Thesec- |     |     |     |     |     |     |     |
| ------------------------------------------ | --- | --- | --- | --- | --- | --- | ------- | --- | --- | --- | --- | --- | --- | --- |
ondinvolvestheKellycriterion-eachtimewedecidetobet,we
|     |     |     |     |     |     |     |     | ElseIfP | a >1/O a : |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ------- | ---------- | --- | --- | --- | --- | --- |
determinethestakeusingtheeighth-KellyHsiehandBarmish K =(P ×Bankroll−(1−P ))/Bankroll
|     |     |     |     |     |     |     |     |     | a  |     | a   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
( 2 01 5 ) . A s p re v io u sl y d i sc u ss e d , t h e f u l l-K e l ly i s c o n s id e r e d =
|     |     |     |     |     |     |     |     |     |  1/ 8 × | K×Bankroll, |     | i f R u l e | E i g | h th -K e l l y |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---------- | ----------- | --- | ----------- | ----- | --------------- |
to o a g g re s siv e , a n d l ea d s t o a l m o s t s u r e ru i n D o t a n ( 2 0 2 0 ) ; Stake=
|                        |     |     |                                |     |     |     |     |     | $   |     |     |             | =    |                  |
| ---------------------- | --- | --- | ------------------------------ | --- | --- | --- | --- | --- | ------ | --- | --- | ----------- | ---- | ---------------- |
|                        |     |     |                                |     |     |     |     |     | 1 00 , |     |     | i f R u l e | Fi x | e d B et t i n g |
| HsiehandBarmish(2015). |     |     | Theeighth-Kellyisaconservative |     |     |     |     |     |        |     |     |             |      |                  |
Bankroll=Bankroll-Stake
| alternative, | that | recommends | betting |     | an eighth | of the | optimal |     |     |     |     |     |     |     |
| ------------ | ---- | ---------- | ------- | --- | --------- | ------ | ------- | --- | --- | --- | --- | --- | --- | --- |
Ifawayteamwins:
betsize.Thisrepresentsamorerealisticscenariothanfixedbet-
|     |     |     |     |     |     |     |     |     | Winnings=(Stake×O |     | )-Stake |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ----------------- | --- | ------- | --- | --- | --- |
ting, as both the odds offered and the bettor’s perceived prob- a
Bankroll=Bankroll+Stake+Winnings
| ability | of the | outcome | generally | influence |     | the choice | of stake |     |     |     |     |     |     |     |
| ------- | ------ | ------- | --------- | --------- | --- | ---------- | -------- | --- | --- | --- | --- | --- | --- | --- |
Matejetal.(2021);JacotandMochkovitch(2023).
Untilendofdatasetisreached
| The | algorithm | used | to conduct | each | betting | simulation | is  |     |     |     |     |     |     |     |
| --- | --------- | ---- | ---------- | ---- | ------- | ---------- | --- | --- | --- | --- | --- | --- | --- | --- |
showninTable1.
Asdiscussed,eachbettingsystemconsistsofastrategyand
a rule, in addition to a predictive model selected on the basis set. A key requirement for the betting simulation was obtain-
of either calibration or accuracy. Following the algorithm de- ing authentic odds published by a bookmaker. To fulfill this
scribedinTable1,wesimulateeachbettingsystemoverasin- requirement, we obtained the publicly available closing mon-
|               |     |                                      |     |     |     |     |     | eyline odds | for the 2018/2019 |     | NBA season, | published |     | by Las |
| ------------- | --- | ------------------------------------ | --- | --- | --- | --- | --- | ----------- | ----------------- | --- | ----------- | --------- | --- | ------ |
| gleNBAseason. |     | MeasuringtheROIachievedbyeachsystem, |     |     |     |     |     |             |                   |     |             |           |     |        |
we compare the profitability of calibration-driven systems to VegassportsbookWestgatesportsbookreviewsonline(2022).
| theiraccuracy-drivencounterparts, |     |     |     | totestourhypothesis. |     |     | The |         |               |         |          |         |       |        |
| --------------------------------- | --- | --- | --- | -------------------- | --- | --- | --- | ------- | ------------- | ------- | -------- | ------- | ----- | ------ |
|                                   |     |     |     |                      |     |     |     | Certain | features were | dropped | from the | dataset | prior | to FS, |
resultsofthisexperimentarediscussedinthenextsection. as a result of showing signs of covariate shift, being a linear
|     |     |     |     |     |     |     |     | combination | of other features, |             | or presenting | only          | null | values. |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------- | ------------------ | ----------- | ------------- | ------------- | ---- | ------- |
|     |     |     |     |     |     |     |     | A list of   | these features     | is provided | in the        | supplementary |      | doc-    |
8. Results
|     |     |     |     |     |     |     |     | ument (see | Table 3). | Many more | features | were | considered |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | --------- | --------- | -------- | ---- | ---------- | --- |
To undertake this research, we obtained NBA data redundant by each of the FS methods employed. The sub-
from the 2014/2015-2018/2019 seasons from basketball- sets generated by each of the FS methods, along with the fea-
|               |     |                      |     |     |        |     |          | tures dropped | and features | selected | by  | each method |     | are pro- |
| ------------- | --- | -------------------- | --- | --- | ------ | --- | -------- | ------------- | ------------ | -------- | --- | ----------- | --- | -------- |
| reference.com |     | Sports-Reference-LLC |     |     | (2022) | We  | used the |               |              |          |     |             |     |          |
2014/2015-2015/2016 seasons as an initial training set. The vided in (see Table 6). Subset B, the optimal feature subset
forcalibration-drivenpredictivemodelling,consistedofthefol-
| models | were | fitted to | this data | during | the | FS and | HPO pro- |     |     |     |     |     |     |     |
| ------ | ---- | --------- | --------- | ------ | --- | ------ | -------- | --- | --- | --- | --- | --- | --- | --- |
cesses. The 2016/2017 season was used as a validation set lowingfeatures:3P,BLK,FT%,ORB,AST%,PreviousSeason
to evaluate model performance during these processes. After Winning Percentage. Subset C, the optimal feature subset for
|        |         |           |      |            |     | 2014/2015- |     | accuracy-driven | predictive | modelling, | consisted |     | of the | follow- |
| ------ | ------- | --------- | ---- | ---------- | --- | ---------- | --- | --------------- | ---------- | ---------- | --------- | --- | ------ | ------- |
| the FS | and HPO | processes | were | completed, |     | the        |     |                 |            |            |           |     |        |         |
2016/2017seasonswereusedasanextendedtrainingset. The ingfeatures: STL%,eFG%,DRB,AST,DRtg,ORtg,3P,Pre-
viousSeasonWinningPercentage.
| predictive | models | were | fitted | to this | data ahead | of  | model se- |     |     |     |     |     |     |     |
| ---------- | ------ | ---- | ------ | ------- | ---------- | --- | --------- | --- | --- | --- | --- | --- | --- | --- |
lection, during which they were evaluated on a test set con- Next, HPO was implemented along each branch using the
sisting of the 2017/2018 season. The best-performing models BO-TPE algorithm. The optimal hyperparameter values iden-
werethenfittedtoafinaltrainingsetspanningthe2014/2015-
|     |     |     |     |     |     |     |     | tified for | each model are | provided | in the | supplementary |     | doc- |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | -------------- | -------- | ------ | ------------- | --- | ---- |
2017/2018 seasons and used to generate predictions for the ument (see Tables 8 and 9). These values were used for all
2018/2019
|     | season | - which | comprised |     | our | betting | simulation | furthermodellingsteps. |     |     |     |     |     |     |
| --- | ------ | ------- | --------- | --- | --- | ------- | ---------- | ---------------------- | --- | --- | --- | --- | --- | --- |
9

Using the optimal feature set and hyperparameter values 25%ofitsinitialbudget,whileitsaccuracy-drivencounterpart
identifiedforeachbranch,themodelswereevaluatedonatest was down approximately 25% (see Fig. 3 circa game 550).
set. TheirscoresareprovidedinTables2and3. This suggests that there was a qualitative difference between
|     |     |     |     |     |     |     | thevaluebetsidentifiedbythemodels. |     |     |     |     | Thebetsidentifiedby |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | ---------------------------------- | --- | --- | --- | --- | ------------------- | --- | --- | --- |
thecalibration-drivenmodelwereeithersuccessfulmoreoften,
Table2:Classwise-ECEachievedonthetestsetbyeachmodelalongthecali-
|     |     |     |     |     |     |     | more profitable, |     | or both, | compared |     | to those | identified |     | by the |
| --- | --- | --- | --- | --- | --- | --- | ---------------- | --- | -------- | -------- | --- | -------- | ---------- | --- | ------ |
brationbranch
Model Classwise-ECE accuracy-drivenmodel. Thisdifferencedisappearedinthesec-
|                    |     |     |     |       |     |     | ond half | of the | season, | when | the systems |     | appeared | to  | consis- |
| ------------------ | --- | --- | --- | ----- | --- | --- | -------- | ------ | ------- | ---- | ----------- | --- | -------- | --- | ------- |
| LogisticRegression |     |     |     | 3.61% |     |     |          |        |         |      |             |     |          |     |         |
RandomForest 4.39% tently place almost identical bets. As a result, the curves re-
semblemirrorimagesofeachothertowardstheendofthesea-
| SupportVectorMachine |     |     |     | 3.23% |     |     |     |     |     |     |     |     |     |     |     |
| -------------------- | --- | --- | --- | ----- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Multi-LayerPerceptron 3.59% son,andbothsystemsgeneratedpositivereturns. However,the
differenceoverthefirsthalfoftheseasonproveddecisive,and
thegapbetweenthebankrollsremainedsignificantbyseason’s
TheSVMmodelwasidentifiedasthebestcalibration-driven
model, achieving a classwise-ECE of 3.23% on the test set. end. Thecalibration-drivenbettingsystemultimatelyachieved
|                   |     |         |      |                 |     |           | a highly | profitable | ROI | of 32.45%, |     | while | the accuracy-driven |     |     |
| ----------------- | --- | ------- | ---- | --------------- | --- | --------- | -------- | ---------- | --- | ---------- | --- | ----- | ------------------- | --- | --- |
| This was followed |     | by MLP, | with | a classwise-ECE |     | of 3.59%, |          |            |     |            |     |       |                     |     |     |
and LR and RF models, with respective classwise-ECEs of systemachievedarespectableROIof5.56%.
3.61%and4.39%(seeTable2).
Table4:Resultsoffixedbettingsimulations
|     |     |     |     |     |     |     | Model |     |     |     |     | Final |     | ROI |     |
| --- | --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- | --- | ----- | --- | --- | --- |
Table3: Accuracyachievedonthetestsetbyeachmodelalongtheaccuracy
Bankroll
branch
| Model |     |     |     | Accuracy |     |     |                       |     |     |     |     |            |     |        |     |
| ----- | --- | --- | --- | -------- | --- | --- | --------------------- | --- | --- | --- | --- | ---------- | --- | ------ | --- |
|       |     |     |     |          |     |     | Calibration-drivenSVM |     |     |     |     | $13,244.51 |     | 32.45% |     |
LogisticRegression 65.69% Accuracy-drivenSVM $10,556.29 5.56%
| RandomForest          |     |     |     | 65.34% |     |     |     |     |     |     |     |     |     |     |     |
| --------------------- | --- | --- | --- | ------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SupportVectorMachine  |     |     |     | 66.55% |     |     |     |     |     |     |     |     |     |     |     |
| Multi-LayerPerceptron |     |     |     | 65.69% |     |     |     |     |     |     |     |     |     |     |     |
8.2. KellyBetting
|          |          |       |     |         |       |             | Next, | we tested | a   | betting | rule based | on  | the Kelly | criterion. |     |
| -------- | -------- | ----- | --- | ------- | ----- | ----------- | ----- | --------- | --- | ------- | ---------- | --- | --------- | ---------- | --- |
| The most | accurate | model | was | the SVM | model | with a test |       |           |     |         |            |     |           |            |     |
Inthissimulation,foreachbetidentifiedbythemodel,thebet-
| setaccuracyof66.55%. |     |     | Theothercandidatepredictivemodels |     |     |     |                |     |           |      |          |        |           |     |        |
| -------------------- | --- | --- | --------------------------------- | --- | --- | --- | -------------- | --- | --------- | ---- | -------- | ------ | --------- | --- | ------ |
|                      |     |     |                                   |     |     |     | tor calculated |     | the stake | as a | function | of the | predicted |     | proba- |
achievedaccuraciesrangingfrom65.34%to65.69%(seeTable
|     |     |     |     |     |     |     | bility and | the | odds offered. |     | This was | done | using | a conserva- |     |
| --- | --- | --- | --- | --- | --- | --- | ---------- | --- | ------------- | --- | -------- | ---- | ----- | ----------- | --- |
3). Asaresult,SVMwasidentifiedasthebestaccuracy-driven
tivevariationoftheKellycriterionknownastheeighth-Kelly.
model.
Fig. 4comparestheperformanceofthecalibration-drivenand
| These two | final | models | (calibration-driven |     |     | SVM and |     |     |     |     |     |     |     |     |     |
| --------- | ----- | ------ | ------------------- | --- | --- | ------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
accuracy-drivenbettingsystemsunderthisrule.
| accuracy-driven | SVM) | were | used | to generate |     | predictions for |     |     |     |     |     |     |     |     |     |
| --------------- | ---- | ---- | ---- | ----------- | --- | --------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Onceagain,bothsystemsidentifiedseverallosingvaluebets
| the2018/2019NBAseason.       |          |        | Takingasinput |                        | thesepredictions |                 |              |            |            |          |               |          |         |          |        |
| ---------------------------- | -------- | ------ | ------------- | ---------------------- | ---------------- | --------------- | ------------ | ---------- | ---------- | -------- | ------------- | -------- | ------- | -------- | ------ |
|                              |          |        |               |                        |                  |                 | early in     | the season | (see       | Fig.     | 4 games       | 0-20).   | This    | was      | fol-   |
| alongwiththebookmaker’sodds, |          |        |               | weimplementedandevalu- |                  |                 |              |            |            |          |               |          |         |          |        |
|                              |          |        |               |                        |                  |                 | lowed by     | several    | spikes     | and      | dips for      | each     | system. | Compared |        |
| ated our betting             | systems. |        | Each system   | was                    | defined          | by a strat-     |              |            |            |          |               |          |         |          |        |
|                              |          |        |               |                        |                  |                 | to the fixed | betting    |            | systems, | the bankrolls |          | were    | much     | more   |
| egy and a rule.              | We       | tested | one strategy  |                        | (bet on          | all value bets) |              |            |            |          |               |          |         |          |        |
|                              |          |        |               |                        |                  |                 | volatile.    | This       | is because | the      | loss on       | a single | bet     | was      | capped |
incombinationwithtwodifferentrules(fixedbettingandKelly
|                                 |     |     |     |                          |     |     | at $100                                     | in the | fixed | betting | systems, | and | capped | at 12.5%     | of  |
| ------------------------------- | --- | --- | --- | ------------------------ | --- | --- | ------------------------------------------- | ------ | ----- | ------- | -------- | --- | ------ | ------------ | --- |
| betting),asdescribedinsection7. |     |     |     | Eachsimulationwascarried |     |     |                                             |        |       |         |          |     |        |              |     |
|                                 |     |     |     |                          |     |     | thebankrollintheeighth-Kellybettingsystems. |        |       |         |          |     |        | Thisincrease |     |
outaccordingtothealgorithmdescribedinTable1.
involatilityexacerbatedtheeffectonthebankrollsofthequal-
difference
|     |     |     |     |     |     |     | itative |     | in bets | identified | by  | each | system | in the | first |
| --- | --- | --- | --- | --- | --- | --- | ------- | --- | ------- | ---------- | --- | ---- | ------ | ------ | ----- |
8.1. FixedBetting
|     |     |     |     |     |     |     | half of | the season. |     | As a result, | by  | the | time the | accuracy- |     |
| --- | --- | --- | --- | --- | --- | --- | ------- | ----------- | --- | ------------ | --- | --- | -------- | --------- | --- |
The first rule we tested was the fixed betting rule. In this drivensystem’sbankrollhadapproximatelyhalvedinsize,the
simulation,foreachvaluebetidentifiedbythemodel,thebet- calibration-drivensystem’sbankrollhadincreasedbythesame
tor placed a bet of $100. We compare the performance of the amount. (see Fig. 4 circa game 500). Volatility continued to
calibration-driven and accuracy-driven betting systems in Fig. beever-present,andthecalibration-drivensystemincreasedits
3. bankroll by almost $15,000 (to reach a peak of approximately
In this simulation, both systems identified several losing $20,000)overthespanofapproximately100games(seeFig. 4
value bets early in the season (see Fig. 3 games 0-20). These circagame800). Whilethemodelsidentifiedalmosttheexact
losses were not significant, as under the fixed betting rule, the same value bets over the second half of the season (as shown
stake was restricted to $100 dollars. The systems frequently inFig. 3),thecurveslooknotatallsimilartowardstheendof
identified value bets throughout the season, rarely opting not theseason. InaKelly-basedbettingsystem,simplyidentifying
to bet on a game. While the pattern of betting appears simi- the same bets is not enough to achieve similar outcomes. In
lar between thetwo systems, the success enjoyedby each dif- thesesystems,thesizeofthebankroll,aswellasthepredicted
fered significantly. By the halfway-point of the season, the probability and the odds offered on each outcome, are crucial
affecting
calibration-drivensystemwasinthemoney, upapproximately factors the returns achieved. This is reflected in Fig.
10

4. The accuracy-driven system consistently diminished as the
end of the season approached, ultimately achieving a negative
ROIof-75.9%. Thecalibration-drivensystemcontinuedtoex-
periencehighvolatility,butmostlyremainedinthemoney,and
concludedtheseasonwithanimpressiveROIof36.93%.
Table5:ResultsofKellybettingsimulations
Model Final ROI
Bankroll
Calibration-drivenSVM $13,692.86 36.93%
Accuracy-drivenSVM $2,409.66 -75.9%
8.3. EvaluationofCentralHypothesis
The experiment was designed to answer the question ”does
selecting a sports betting model based on calibration, rather
thanaccuracy,allowforgreaterprofitgeneration?”. Toanswer
this,weexamineTable6.
Both models frequently identified value bets, with
calibration-driven systems betting on 87.55% of games,
and accuracy-driven systems betting on 89.89% of games.
Bothmodelsalsohadsimilarsuccessrates,withtheaccuracy-
driven systems winning 38.46% of bets placed, and the
calibration-driven systems winning a slightly higher 38.8%
of bets. Unsurprisingly, the accuracy-driven model was the
moreaccurateofthetwo(accuracyof64.62%versus64.27%),
while the calibration-driven model was more well-calibrated
(classwise-ECE of 4.46% versus 5.03%). Ultimately, the
metricofprimaryconcerntobettorsisROI.Overthetworules
(fixed betting and Kelly betting), the maximum ROI achieved
by a calibration-driven betting system was 36.93% (achieved
using the eighth-Kelly betting rule to determine the stake).
The maximum ROI achieved by an accuracy-driven system
was 5.56% (under the fixed betting rule). Calibration-driven
betting systems were also more profitable on average, with a
highly lucrative average ROI of 34.69%, compared to an ROI
of-35.17%asachievedbyaccuracy-drivenbettingsystemson
average.
In the next section, we reflect on these results and discuss
theirimplications.
11

Figure3:Bankrollsoverthecourseofthe2018/2019NBAseasonunderthefixedbettingrule.Thebluecurverepresentsthebankrollofthebettingsystemusingthe
calibration-drivenpredictivemodel,whiletheorangecurverepresentsitsaccuracy-drivencounterpart.Thebrokenblacklinerepresentstheinitialbankroll.Curves
whichfinishabovethislineearnaprofitandareconsideredsuccessfulbettingsystems.
Figure4:Bankrollsoverthecourseofthe2018/2019NBAseasonundertheEighth-Kellybettingrule.Thebluecurverepresentsthebankrollofthebettingsystem
usingthecalibration-drivenpredictivemodel,whiletheorangecurverepresentsitsaccuracy-drivencounterpart.Thebrokenblacklinerepresentstheinitialbankroll.
Curveswhichfinishabovethislineearnaprofitandareconsideredsuccessfulbettingsystems.
Table6:Comparisonofcalibration-drivenandaccuracy-drivenbettingsystems
Model % Games Bet %BetsWon Accuracy Classwise- Maximum Average
|                    | On     |       |        | ECE   | ROI    | ROI    |
| ------------------ | ------ | ----- | ------ | ----- | ------ | ------ |
| Calibration-driven | 87.55% | 38.8% | 64.27% | 4.46% | 36.93% | 34.69% |
SVM
| Accuracy-drivenSVM | 89.89% | 38.46% | 64.62% | 5.03% | 5.56% | -35.17% |
| ------------------ | ------ | ------ | ------ | ----- | ----- | ------- |
12

9. Discussion favourable. Thisbehavioursuggeststheaccuracy-drivenmodel
mayhavebeenoverconfidentinitspredictions,comparedtothe
In this paper, we aimed to devise a data-driven approach to calibration-drivenmodel. Thisisawellknownissuefortradi-
sportsbetting. FocusingontheNBA,wesetouttoshowthatit tional classification models Kwok (2000). It has been shown
is possible to leverage data to make a profit over a single sea- thatincircumstanceswheremodelsshouldbeuncertainabout
son. Identifying a gap in the literature, we hypothesised that thelabel(suchasinregionsofsparsedata),thetendencyisto
accuracyisnotthemostappropriatemetrictoevaluatetheper- outputamoreextreme,unrepresentativeandoverconfidentpre-
formanceofthepredictivemodelinasportsbettingsystem,and diction MacKay (1992). Examining the distribution of value
thatbettingsystemswouldbemoreprofitableifcalibrationwas betsidentifiedbyeachmodel, weseeevidenceofthis. Fig. 5
usedinstead. shows a scatter plot of the model’s predicted probability ver-
To test this hypothesis, we designed two competing betting sus the probability implied by the bookmaker’s odds, for all
systems, one equipped with a predictive model selected based value bets identified by the calibration-driven SVM, and the
oncalibration, theotherwithamodelselectedbasedonaccu- accuracy-drivenSVM,respectively.
racy. Usingthesemodelstogeneratepredictionsforallgames Wecansee fromFig. 5(a) thatthe valuebets identifiedby
in an NBA season, we ran betting simulations where the sys- the calibration-driven model are approximately uniformly dis-
temsidentifiedvaluebets(bettingopportunitieswherethepre- tributed (ignoring the extreme ends of the probability range).
dicted probability of victory was greater than the probability In contrast, the value bets identified by the accuracy-driven
impliedbythebookmaker’sodds)andusedeitherafixedbet- model are much more unevenly distributed (see Fig. 5 (b)).
ting rule, or a variation of the Kelly criterion to determine the The bulk of these points lie in one of two regions, forming
sizeofeachbet.Measuringthereturnsachievedbyeachbetting two clusters towards each end of the probability range, with
system,wewereabletocomparetheprofitabilityofcalibration- much fewer value bets found in the middle region. Addition-
driven systems and accuracy-driven systems. To the authors’ ally, this set of predictions exhibits greater variance than its
knowledge, this work represents the first attempt to study the calibration-driven counterpart (0.036 versus 0.034). We can
effectonprofitgenerationofselectingasportsbettingmodelon treattheimpliedprobabilityasaproxyforthetrueprobability
thebasisofcalibration, asopposedtothetraditionalapproach Wheatcroft (2020). In this case, the accuracy-driven model’s
of selecting the most accurate model. Another novelty of this predictions appear further from the ground truth, compared to
work comes in the form of the features used in the predictive the calibration-driven model. Knowing this, the fact that the
model.WhileacommonapproachforNBAgameoutcomepre- accuracy-driven betting systems lost a higher percentage of
dictionistouseboxscorestatisticsaveragedovertheseasonto betscomesasnosurprise, aspoorlycalibratedmodelstendto
date,weshowthataveragingdifferencesinboxscorestatistics beoverconfidentonincorrectpredictionsKrishnanandTickoo
versus opponents over the season to date can result in similar (2020);Guoetal.(2017). Thisfurtheremphasisestheneedfor
success. awell-calibratedmodel.
Basing model selection on calibration led to profitable bet- While the results are encouraging, a few critiques can be
ting systems in all cases, with an average ROI of 34.69%, made. The most obvious is the use of a single season for the
and an ROI of 36.93% in the most profitable system. In con- bettingexperiments,asnoguaranteecanbemadethatsystems
trast, basing model selection on accuracy led to an ROI of - whichweresuccessfulinthisparticularseasonwouldhavebeen
35.17%onaverageand5.56%inthebestcase,withtheworst- similarly profitable over other seasons. Further, the constraint
performing system (which used the eighth-Kelly betting rule) imposedonpredictionsalongthecalibrationbranchofthepre-
losingover75%ofitswealth. Thisreiteratesthedangerofus- dictive modelling pipeline (requiring at least 80% of the bins
ing a Kelly-based betting system, especially when the model tobenon-empty)wassomewhatarbitrary,andbasedontheau-
is not well-calibrated. In the case of our best-performing bet- thors’ domain knowledge. Perhaps a better solution could be
ting system, we showed that bettors can increase their wealth found to deal with the limitation of the classwise-ECE men-
bymorethanathirdoverasingleseason. Theseexcitingfind- tionedinsection3.
ingssupportourconjecturethatinadata-drivensportsbetting This research also leaves room for future work. One could
system, basing model selection on calibration, rather than ac- experimenttofindtheoptimalbettingstrategyandruletomax-
curacy, leads to greater profit generation. This reiterates the imise profits. Another interestingidea would beto investigate
findingsofHuba´cˇekandcolleagues,whoshowedthatoptimis- therelationshipbetweencalibrationandaccuracy. Historically,
ingfordecorrelationwiththebookmaker’soddsleadstogreater bookmakers’ accuracy in predicting NBA game winners is in
returnsthanoptimisingforaccuracyHuba´cˇeketal.(2019). the region of 69±2.5% Huba´cˇek et al. (2019). This begs the
Anotherinterestingfindingofourworkrelatestothediffer- question, is there a limit to the accuracy that one can consis-
enceinthegamesidentifiedasvaluebetsbyeachfinalmodel. tentlyachieveinpredictingNBAgameoutcomes? Ifitexists,
The accuracy-driven SVM identified more value bets than the what is the limit that accuracy tends to, as the classwise-ECE
calibration-driven SVM (betting on 89.89% of games com- tendstozero?
pared to 87.55%) and had a lower success rate (38.46% ver- Wehaveestablishedablueprintfordevelopingadata-driven
sus 38.8%). This could suggest a higher number of the value sportsbettingsystem, andshownthatwhenevaluatingpredic-
bets identified by the accuracy-driven model were false posi- tivemodelsforthesportsbettingproblem,calibrationisamore
tives,i.e.bettingopportunitieswheretheoddswerenotactually usefulmetricthanaccuracy.Beyondtherealmofsportsbetting,
13

(a) Scatter plot of predicted probability versus implied probability for(b) Scatter plot of predicted probability versus implied probability for
eachgameidentifiedasavaluebetbythecalibration-drivenSVM. eachgameidentifiedasavaluebetbytheaccuracy-drivenSVM.
Figure5:Comparisonofscatterplotsshowingthepredictedprobabilityversusimpliedprobabilityforeachvaluebetidentifiedbythepredictivemodels(calibration-
drivenSVM,andaccuracy-drivenSVM,respectively).Allpointsliebelowtheliney=xasavaluebetisdefinedasoneforwhichthemodel’spredictedprobability
isgreaterthantheprobabilityimpliedbythebookmaker’sodds(x>y).
| calibration | may be a more | important | metric | than accuracy | in  |                  |                                      |                  |
| ----------- | ------------- | --------- | ------ | ------------- | --- | ---------------- | ------------------------------------ | ---------------- |
|             |               |           |        |               |     | Barnett,T.,2010. | Applyingthekellycriteriontolawsuits. | Law,Probability& |
anysettingwherethepredictedprobabilityisusedfordecision- Risk9,139–147.
making. Thisappliestomanyproblems,suchasweatherfore- basketballgeek,2023.Data.URL:http://www.basketballgeek.com/.
|     |     |     |     |     |     | Binder,M.,Moosbauer,J.,Thomas,J.,Bischl,B.,2020. |     | Multi-objectivehy- |
| --- | --- | --- | --- | --- | --- | ------------------------------------------------ | --- | ------------------ |
castinganddiagnosisofdisease. Modellerswhospendcount- perparametertuningandfeatureselectionusingfilterensembles, in: Pro-
lesshourstryingtoincreasetheaccuracyofprobabilisticclassi- ceedingsofthe2020geneticandevolutionarycomputationconference,pp.
| fiersmaybefocusingonthewrongmetric,andcouldbebetter |     |     |     |     |     | 471–479. |     |     |
| --------------------------------------------------- | --- | --- | --- | --- | --- | -------- | --- | --- |
Bunker,R.P.,Thabtah,F.,2019.Amachinelearningframeworkforsportresult
| served by | trying to minimise | the | classwise-ECE. | Practical | ap- |     |     |     |
| --------- | ------------------ | --- | -------------- | --------- | --- | --- | --- | --- |
prediction.Appliedcomputingandinformatics15,27–33.
plicationsofourresultsareclear-sportsbettorscanadoptour
|                                 |     |     |                            |     |     | Cao,C.,2012. | Sportsdataminingtechnologyusedinbasketballoutcomepre- |     |
| ------------------------------- | --- | --- | -------------------------- | --- | --- | ------------ | ----------------------------------------------------- | --- |
| blueprinttoincreasetheirwealth. |     |     | Finally,ourfindingscanhelp |     |     | diction.     |                                                       |     |
bookmakerstoo. Beforesettingtheodds, thebookmakergen- Cheng,G.,Zhang,Z.,Kyebambe,M.N.,Kimbugwe,N.,2016. Predictingthe
|              |                  |      |             |               |     | outcomeofnbaplayoffsbasedonthemaximumentropyprinciple. |     | Entropy |
| ------------ | ---------------- | ---- | ----------- | ------------- | --- | ------------------------------------------------------ | --- | ------- |
| erates their | own predictions. | They | can use the | classwise-ECE |     |                                                        |     |         |
18,450.
torevealhowfarfromthetrueprobabilitytheirpredictionslie. Cortis,D.,2015.Expectedvaluesandvariancesinbookmakerpayouts:Athe-
This could be an immensely valuable asset for their risk man- oreticalapproachtowardssettinglimitsonodds. TheJournalofPrediction
Markets9,1–14.
agementteam.
Cortis,D.,2016.BettingMarkets:Definingoddsrestrictions,exploringmarket
|     |     |     |     |     |     | inefficienciesandmeasuringbookmakersolvency. |     | Ph.D.thesis.University |
| --- | --- | --- | --- | --- | --- | -------------------------------------------- | --- | ---------------------- |
ofLeicester.
Acknowledgment
databasketball,2023.Home.URL:https://databasketball.com/.
Delashmit,W.H.,Manry,M.T.,etal.,2005.Recentdevelopmentsinmultilayer
perceptronneuralnetworks,in:ProceedingsoftheseventhAnnualMemphis
| This research | builds upon | work | carried out | as part | of a dis- |     |     |     |
| ------------- | ----------- | ---- | ----------- | ------- | --------- | --- | --- | --- |
AreaEngineeringandScienceConference,MAESC.
sertationforthedegreeofMasterofScienceinDataScienceat
Dotan,G.,2020.BeatingtheBook:AMachineLearningApproachtoIdentify-
theUniversityofBath.Theauthorswouldliketoextendthanks inganEdgeinNBABettingMarkets.UniversityofCalifornia,LosAngeles.
to Dr. Alessio Guglielmi from the University of Bath for his Dutta, S., Jacobson, S.H., Sauppe, J.J., 2017. Identifying ncaa tournament
|                                      |     |     |                    |     |     | upsetsusingbalanceoptimizationsubsetselection. |     | JournalofQuantitative |
| ------------------------------------ | --- | --- | ------------------ | --- | --- | ---------------------------------------------- | --- | --------------------- |
| supportandguidanceduringthisprocess. |     |     | Thisresearchdidnot |     |     |                                                |     |                       |
AnalysisinSports13,79–93.
receiveanyspecificgrantfromfundingagenciesinthepublic,
|             |                   |          |             |       |      | Edwards,W.,1955. | Thepredictionofdecisionsamongbets. | Journalofexper- |
| ----------- | ----------------- | -------- | ----------- | ----- | ---- | ---------------- | ---------------------------------- | --------------- |
| commercial, | or not-for-profit | sectors. | The authors | would | like |                  |                                    |                 |
imentalpsychology50,201.
Ganguly,S.,Frank,N.,2018.Theproblemwithwinprobability,in:2018MIT
tothankSportsReferenceLLCformakingNBAdataavailable
SloanSportsAnalyticsConference.
| to researchers | and basketball | fanatics | alike, and | the | American |     |     |     |
| -------------- | -------------- | -------- | ---------- | --- | -------- | --- | --- | --- |
Guo,C.,Pleiss,G.,Sun,Y.,Weinberger,K.Q.,2017.Oncalibrationofmodern
sportsbookWestgateformakingtheirNBAoddsdataavailable neuralnetworks,in: Internationalconferenceonmachinelearning,PMLR.
on the website sportsbookreviewsonline.com. Finally, the au- pp.1321–1330.
thorsaregratefultoProf.KongFattWong-LinfromUlsterUni- Hamadani, B., 2006. Predicting the outcome of nfl games using ma-
URLhttp://cs229.stanford.edu/proj2006/BabakHamadani-
chinelearning.
versityforhisvaluablecommentsandsuggestions.
PredictingNFLGames.pdf.
Hazan,E.,Klivans,A.,Yuan,Y.,2017.Hyperparameteroptimization:Aspec-
tralapproach.arXivpreprintarXiv:1706.00764.
References Horvat,T.,Job,J.,2019. Importanceofthetrainingdatasetlengthinbasket-
ballgameoutcomepredictionbyusingnaiveclassificationmachinelearn-
|                              |     |                                      |     |     |     | ingmethods. | Elektrotehnisˇkivestnik-JournalofElectricalEngineeringand |     |
| ---------------------------- | --- | ------------------------------------ | --- | --- | --- | ----------- | --------------------------------------------------------- | --- |
| Alonso,R.P.,Babac,M.B.,2022. |     | Machinelearningapproachtopredictinga |     |     |     |             |                                                           |     |
ComputerScience,sv86,197–202.
basketballgameoutcome.InternationalJournalofDataScience7,60–77.
14

Horvat,T.,Job,J.,2020.Theuseofmachinelearninginsportoutcomepredic- tionalsymposiumonintelligentsystemsandinformatics, IEEE.pp.309–
tion:Areview. WileyInterdisciplinaryReviews:DataMiningandKnowl- 312.
edgeDiscovery10,e1380. NBA,2023.Stats.URL:https://www.nba.com/stats.
Hsieh,C.H.,Barmish,B.R.,2015.Onkellybetting:Somelimitations,in:2015 Nixon,J.,Dusenberry,M.W.,Zhang,L.,Jerfel,G.,Tran,D.,2019. Measuring
53rdAnnualAllertonConferenceonCommunication,Control,andCom- calibrationindeeplearning.,in:CVPRWorkshops.
puting(Allerton),pp.165–172.doi:10.1109/ALLERTON.2015.7447000. Pai,P.F.,ChangLiao,L.H.,Lin,K.P.,2017. Analyzingbasketballgamesbya
Huba´cˇek,O.,Sˇourek,G.,Zˇelezny`,F.,2019. Exploitingsports-bettingmarket supportvectormachineswithdecisiontreemodel. NeuralComputingand
usingmachinelearning.InternationalJournalofForecasting35,783–796. Applications28,4159–4167.
Hutter,F.,Kotthoff,L.,Vanschoren,J.,2019. Automatedmachinelearning: Pfandzelter,T.,Bermbach,D.,2019. Iotdataprocessinginthefog:Functions,
methods,systems,challenges.SpringerNature. streams,orbatchprocessing?,in: 2019IEEEInternationalconferenceon
Injadat,M.,Salo,F.,Nassif,A.B.,Essex,A.,Shami,A.,2018. Bayesianopti- fogcomputing(ICFC),IEEE.pp.201–206.
mizationwithmachinelearningalgorithmstowardsanomalydetection,in: Posocco,N.,Bonnefoy,A.,2021. Estimatingexpectedcalibrationerrors,in:
2018IEEEglobalcommunicationsconference(GLOBECOM),IEEE.pp. InternationalConferenceonArtificialNeuralNetworks,Springer.pp.139–
1–6. 150.
Ivankovic´, Z., Rackovic´, M., Markoski, B., Radosav, D., Ivkovic´, M., 2010. Pratt,J.W.,Gibbons,J.D.,2012. Conceptsofnonparametrictheory. Springer
Analysisofbasketballgamesusingneuralnetworks,in:201011thInterna- Science&BusinessMedia.
tionalSymposiumonComputationalIntelligenceandInformatics(CINTI), Rotando,L.M.,Thorp,E.O.,1992. Thekellycriterionandthestockmarket.
IEEE.pp.251–256. TheAmericanMathematicalMonthly99,922–931.
Jacot,B.P.,Mochkovitch,P.V.,2023. Kellycriterionandfractionalkellystrat- Salo,F.,Injadat,M.,Moubayed,A.,Nassif,A.B.,Essex,A.,2019. Cluster-
egyfornon-mutuallyexclusivebets. JournalofQuantitativeAnalysisin ingenabledclassificationusingensemblefeatureselectionforintrusionde-
Sports. tection,in: 2019InternationalConferenceonComputing,Networkingand
KellyJr,J.L.,2011. Anewinterpretationofinformationrate,in: TheKelly Communications(ICNC),IEEE.pp.276–281.
capitalgrowthinvestmentcriterion: theoryandpractice.WorldScientific, Smola, A.J., Scho¨lkopf, B., 2004. A tutorial on support vector regression.
pp.25–34. Statisticsandcomputing14,199–222.
Kira,K.,Rendell,L.A.,1992. Apracticalapproachtofeatureselection,in: Snoek,J.,Larochelle,H.,Adams,R.P.,2012. Practicalbayesianoptimization
Machinelearningproceedings1992.Elsevier,pp.249–256. ofmachinelearningalgorithms.Advancesinneuralinformationprocessing
Kotsiantis,S.B.,Kanellopoulos,D.,Pintelas,P.E.,2006.Datapreprocessingfor systems25.
supervisedleaning.Internationaljournalofcomputerscience1,111–117. Sports-Reference-LLC,2022. Basketballstatisticsandhistory. URL:https:
Krishnan, R., Tickoo, O., 2020. Improvingmodelcalibrationwithaccuracy //www.basketball-reference.com/.
versusuncertaintyoptimization.AdvancesinNeuralInformationProcessing sportsbookreviewsonline, 2022. NBA Odds Archives.
Systems33,18237–18248. Https://www.sportsbookreviewsonline.com/scoresoddsarchives/nba.
Kull,M.,PerelloNieto,M.,Ka¨ngsepp,M.,SilvaFilho,T.,Song,H.,Flach,P., Sugiyama,M.,Krauledat,M.,Mu¨ller,K.R.,2007. Covariateshiftadaptation
2019. Beyondtemperaturescaling: Obtainingwell-calibratedmulti-class byimportanceweightedcrossvalidation. JournalofMachineLearningRe-
probabilitieswithdirichletcalibration.Advancesinneuralinformationpro- search8.
cessingsystems32. Thorp,E.O.,1975.Portfoliochoiceandthekellycriterion,in:Stochasticopti-
Kumar, A., Liang, P.S., Ma, T., 2019. Verifieduncertaintycalibration. Ad- mizationmodelsinfinance.Elsevier,pp.599–619.
vancesinNeuralInformationProcessingSystems32. Thorp,E.O.,2008.Thekellycriterioninblackjacksportsbetting,andthestock
Kumar,V.,Minz,S.,2014. Featureselection:aliteraturereview. SmartCR4, market,in:Handbookofassetandliabilitymanagement.Elsevier,pp.385–
211–229. 428.
Kwok,J.T.Y.,2000. Theevidenceframeworkappliedtosupportvectorma- Torres,R.A.,Hu,Y.,2013.Predictionofnbagamesbasedonmachinelearning
chines.IEEETransactionsonNeuralNetworks11,1162–1173. methods.UniversityofWisconsin,Madison.
Labayen,V.,Magan˜a,E.,Morato´,D.,Izal,M.,2020. Onlineclassificationof Tran,T.,2016. PredictingNBAgameswithmatrixfactorization. Ph.D.thesis.
useractivitiesusingmachinelearningonnetworktraffic. ComputerNet- MassachusettsInstituteofTechnology.
works181,107557. Wah,Y.B.,Ibrahim,N.,Hamid,H.A.,Abdul-Rahman,S.,Fong,S.,2018.Fea-
scikitlearn,2022. Randomforestclassifier. URL:https://scikit-learn. tureselectionmethods:Caseoffilterandwrapperapproachesformaximis-
org. ingclassificationaccuracy.PertanikaJournalofScience&Technology26.
legalsportsbetting,2022.Howmuchmoneydoamericansbetonsports? URL: Wheatcroft,E.,2020.Profitingfromoverreactioninsoccerbettingodds.Jour-
https://www.legalsportsbetting.com. nalofQuantitativeAnalysisinSports16,193–209.
Levitt,S.D.,2004. Whyaregamblingmarketsorganisedsodifferentlyfrom Xiao,C.,Ye,J.,Esteves,R.M.,Rong,C.,2016. Usingspearman’scorrelation
financialmarkets? TheEconomicJournal114,223–246. coefficientsforexploratorydataanalysisonbigdataset. Concurrencyand
Li,J.,Cheng,K.,Wang,S.,Morstatter,F.,Trevino,R.P.,Tang,J.,Liu,H.,2017. Computation:PracticeandExperience28,3866–3878.
Featureselection:Adataperspective.ACMcomputingsurveys(CSUR)50, Yang,L.,Muresan,R.,Al-Dweik,A.,Hadjileontiadis,L.J.,2018.Image-based
1–45. visibilityestimationalgorithmforintelligenttransportationsystems. IEEE
Liang,Y.,Liu,C.,Luan,X.Z.,Leung,K.S.,Chan,T.M.,Xu,Z.B.,Zhang,H., Access6,76728–76740.
2013. Sparselogisticregressionwithal1/2penaltyforgeneselectionin Yang,L.,Shami,A.,2020. Onhyperparameteroptimizationofmachinelearn-
cancerclassification.BMCbioinformatics14,1–12. ingalgorithms:Theoryandpractice.Neurocomputing415,295–316.
Lin,J.,Short,L.,Sundaresan,V.,2014.Predictingnationalbasketballassocia- Zdravevski,E.,Kulakov,A.,2010. Systemforpredictionofthewinnerina
tionwinners.CS229FINALPROJECT,1–5. sportsgame,in:ICTInnovations2009,Springer.pp.55–63.
Loeffelholz,B.,Bednar,E.,Bauer,K.W.,2009. Predictingnbagamesusing Zhang,G.P.,2000.Neuralnetworksforclassification:asurvey.IEEETransac-
neuralnetworks.JournalofQuantitativeAnalysisinSports5. tionsonSystems,Man,andCybernetics,PartC(ApplicationsandReviews)
Luo,G.,2016. Areviewofautomaticselectionmethodsformachinelearn- 30,451–462.
ingalgorithmsandhyper-parametervalues. NetworkModelingAnalysisin Zhang,J.,Jin,R.,Yang,Y.,Hauptmann,A.,2003.Modifiedlogisticregression:
HealthInformaticsandBioinformatics5,1–16. Anapproximationtosvmanditsapplicationsinlarge-scaletextcategoriza-
MacKay, D.J., 1992. Theevidenceframeworkappliedtoclassificationnet- tion.
works.Neuralcomputation4,720–736. Zheng,A.,Casari,A.,2018.Featureengineeringformachinelearning:princi-
Matej, U., Gustav, Sˇ., Ondˇrej, H., Filip, Zˇ., 2021. Optimal sports betting plesandtechniquesfordatascientists.”O’ReillyMedia,Inc.”.
strategies in practice: an experimental review. IMA Journal of Manage- Zimmermann, A., Moorthy, S., Shi, Z., 2013. Predicting college basket-
mentMathematics32,465–489. URL:https://arxiv.org/abs/2107. ballmatchoutcomesusingmachinelearningtechniques: someresultsand
08827,doi:10.1093/imaman/dpaa029. lessonslearned.arXivpreprintarXiv:1310.3607.
Miljkovic´,D.,Gajic´,L.,Kovacˇevic´,A.,Konjovic´,Z.,2010. Theuseofdata
miningforbasketballmatchesoutcomesprediction,in: IEEE8thinterna-
15
