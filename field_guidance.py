"""Field-level operator guidance, shared by keyboard and pointer navigation."""
import streamlit as st
from config import SORA_TABLE_14, sora_step_url
from mission import ANNEX_E, INDICATIONS

GUIDES = [
    ("gw_panel|gw_[0-9a-f]+_(basis|limit|ref)", "ground_rx",
     "Візьміть межу очікування з методики ділянки або виберіть підтверджену умову зони. Наприклад, за межі 1 с пауза між прийманнями 4 с дає 3 с перевищення. У полі підстави вкажіть пункт методики.",
     "Use the segment test procedure or a confirmed zone condition. At a 1 s limit, a 4 s reception gap contributes 3 s over limit. Cite the procedure section as the basis."),
    ("gw_[0-9a-f]+_fresh", "seq",
     "Увімкніть для одного потоку з розгорнутою нумерацією. Після номера 12 запізнілий номер 11 і повтор номера 12 не поновлюють відлік. Перевірте скидання й переходи лічильника через максимум.",
     "Enable for one stream with unwrapped sequence numbers. After 12, a late 11 or repeated 12 does not reset the timer. Check resets and counter wraps."),
    ("gw_[0-9a-f]+_(scope|start|end|offset)", "trial",
     "Звірте мітки ділянки із записом наземної станції. Для вікна [12, 32) ураховується частина перевищення після 12 с. Для бортового вікна перенесіть початок його шкали на шкалу приймача за незалежною синхронізацією.",
     "Match segment boundaries to the ground recording. In [12, 32) only excess after 12 s counts. To reuse an onboard window, locate its time origin on the receiver clock using independent synchronisation."),
    ("packet_limit_mode", "packet_method",
     "Оберіть джерело межі для L₉₅ додаткової затримки. Якщо методика випробування визначає профіль, оберіть його зі списку. Для своєї методики виберіть власну межу та зазначте її підставу.",
     "Choose the basis for the L₉₅ excess delay limit. If the test procedure specifies a profile, select it from the list. For your own procedure, select a custom limit and cite its basis."),
    ("packet_limit_reference", "packet_method",
     "Вкажіть документ, редакцію й пункт, де задано межу саме для L₉₅ додаткової затримки повідомлень. Перенесіть із джерела значення, одиниці та знак нерівності.",
     "Cite the document, revision and section specifying the L₉₅ excess message delay limit. Copy the value, unit and comparison operator from the source."),
    ("radio_interval_(mode|limit|reference)", "engineering", "Виберіть найбільший допустимий час між спостереженнями. Візьміть допустимий інтервал із плану випробувань і зазначте його пункт. Якщо межу не задано, оберіть опис запису без порога.", "Choose the maximum interval between observations. Use the interval specified in the test plan and cite the section. If no limit is specified, select the option to describe the recording without a limit."),
    ("phase_[0-9a-f]+_(enabled|reference_start|reference_end|phase_start|phase_end)", "engineering",
     "Візьміть межі двох подій з цього сеансу, у секундах від першої бортової мітки. Наприклад, [12, 32) і [32, 52). Локальний P₀₅ показує варіацію в ділянці, контрольний P₀₅ зберігає міжділянковий зсув. Перевірте стабільність годинників.",
     "Use the event boundaries from this session, in seconds from the first onboard timestamp, e.g. [12, 32) and [32, 52). Local P₀₅ measures within-window variation; reference P₀₅ retains between-window shifts. Check clock stability."),
    ("cmd_(doc|manual)_sign", "timing", "Перенесіть знак з умови. Рівно 500 мс задовольняє ≤ 500 мс, але виходить за строгу межу < 500 мс.", "Use the sign from the criterion. Exactly 500 ms satisfies ≤ 500 ms and falls outside < 500 ms."),
    ("recording_.*_(changed|change_detail|retest)|config_history", "moc_scope", "Звірте конфігурацію із протоколом. Наприклад, після заміни антени вкажіть, що було встановлено під час першого запису, та ідентифікатор повторного сеансу. Посилання вносить оператор.", "Compare the configuration with the test record. For an antenna replacement identify the original antenna and cite the repeat session. The operator supplies the reference."),
    ("cmd_error_ms_.*", "timing", "Вкажіть верхню межу похибки саме різниці міток після синхронізації з урахуванням дрейфу та роздільності запису. Наприклад, 605 ± 20 мс дає 585–625 мс: результат щодо межі 600 мс невизначений. Це інженерна оцінка для сеансу.", "Enter a bound on the timestamp difference after synchronisation, including drift and recording resolution. For example, 605 ± 20 ms spans 585–625 ms, so the decision at 600 ms is indeterminate. This is a session-specific engineering estimate."),
    ("cmd_rationale", "timing", "Для використання межі у висновку про ділянку вкажіть документ і причину. Наприклад, час для переходу в режим утримання за процедурою підходу. Для порівняння записів поле можна залишити порожнім.", "To apply the limit to this segment cite its basis, for example the time allowed for entering hold mode under the approach procedure. Leave blank for a comparison of logs."),
    ('trial_panel|trial_enabled', 'trial', 'Виберіть ділянку місії й подію, яку хочете виміряти. Наприклад, для підходу до місця доставки запишіть час команди пульта та момент зміни режиму на борту на спільній шкалі. Позначте початок і кінець підходу. Увімкніть план, щоб вибрати властивість і описати умови.', 'Choose the mission segment and event to measure. For example, on a delivery approach record the controller command and onboard mode change on a common clock. Mark the start and end of the approach. Enable the plan to select the property and conditions.'),
    ('trial_topic|trial_custom_topic', 'trial', 'Виберіть спостережувану подію. Наприклад, для пауз телеметрії потрібні часи приймання одного потоку на землі. Для іншого питання впишіть, яку подію має зафіксувати обладнання.', 'Choose an observable event. For telemetry gaps, for example, record arrival times for one stream at the ground station. For another question describe the event to capture.'),
    ('trial_phase|mission_phase_.*', '1', 'Вкажіть ділянку, для якої потрібен висновок. Наприклад, підхід до місця доставки від входу в зону приймання до зависання.', 'Identify the segment covered by the conclusion, for example the delivery approach from entry into the receiving area until hover.'),
    ('trial_path(_custom)?', 'c2', 'За схемою маршруту опишіть заплановану радіотрасу між пультом і бортом. Наприклад, біля складу будівля може перекривати пряму радіовидимість.', 'Describe the planned controller-to-aircraft radio path using the route diagram. For example, a warehouse may screen the path on approach.'),
    ('trial_log_.*_path(_custom)?', 'c2', 'Опишіть фактичну радіотрасу під час запису. Наприклад, відкритий стендовий майданчик. Зіставте її з умовами ділянки місії.', 'Describe the actual radio path during recording, for example an unobstructed test site. Compare it with the planned segment.'),
    ('trial_log_.*_visual', '6', 'За протоколом вкажіть, чи пілот бачив БАС на цій ділянці. Наприклад, VLOS під час усього контрольного проходу.', 'Use the trial record to identify aircraft visibility, e.g. VLOS throughout the test pass.'),
    ('trial_log_.*_scope', 'trial', 'Вкажіть комплектацію, часові межі й відмінності. Наприклад, 12:10–12:12, штатний пульт, відкритий майданчик, у місії передбачена забудова.', 'Record equipment, time window and differences, e.g. 12:10–12:12, stock controller, open test site, buildings on the mission route.'),
    ('mission_task.*|mission_profile_panel', '1', 'Оберіть завдання з плану операції, наприклад огляд споруди. Для власного варіанта коротко опишіть очікуваний результат.', 'Select the task from the operational plan, e.g. structural inspection. For a custom entry state the intended outcome.'),
    ('mission_role.*|mission_use_.*', 'c2', 'Позначте, для чого на ділянці використовують зв’язок, наприклад ручне керування, отримання координат чи попередження.', 'Identify the link functions used on this segment, e.g. manual control, position updates or alerts.'),
    ('zone_panel|zone_kinds|zone_location', 'zone', 'Звірте назву зони, дату та вид умови з офіційною публікацією для місця польоту. Наприклад, оберіть операційні умови, якщо документ обмежує виконання вашої операції.', 'Check the zone name, date and condition category against the local publication. For example, select operating conditions for a provision limiting your operation.'),
    ('zone_terms_.*|zone_ref_.*', 'zone', 'Перенесіть формулювання, адресата, пункт і редакцію місцевого документа. Наприклад, запишіть, для якої послуги та ділянки задано частоту оновлення.', 'Record the wording, addressee, section and edition of the local provision. For an update rate identify the service and segment it covers.'),
    ('zone_(gap_.*|limit_.*|manual_limit_.*|match_.*)', 'zone', 'Для найбільшої паузи звірте точку приймання, потік та ділянку. Для офіційної межі потрібен пункт місцевого документа.', 'For maximum gap check the receiver, stream and segment. Cite the local provision for a documented limit.'),
    ('timing_panel|timing_topic', 'timing', 'Оберіть дві події. Наприклад, команду видано на 10 000 мс, режим змінився на 10 320 мс. Час виконання становить 320 мс.', 'Choose the two events. For example, command issued at 10,000 ms and mode changed at 10,320 ms gives 320 ms.'),
    ('cmd_reference|cmd_doc_ms', 'timing', 'Вкажіть документ операції, пункт, подію виконання та максимальний час. Уточніть, від якої події і до якої вимірюють час. У фінальному MoC EASA на с. 14 наведено приклад обґрунтування заявником.', 'Identify the operational document, section, execution event and maximum time. Identify the events that start and end the measurement. Page 14 of the final EASA MoC illustrates applicant justification.'),
    ('cmd_manual_ms|override_delay_.*|override_profile_.*', 'engineering', 'Для порівняння введіть власний критерій саме для вибраного вимірювання. Наприклад, максимум 900 мс для виконання команди або окрема межа L₉₅ для запису телеметрії.', 'Enter a comparison criterion for the selected measurement, e.g. a 900 ms maximum command execution time or a separate L₉₅ threshold for recorded telemetry.'),
    ('cmd_scope_.*', 'timing', 'Звірте перелік команд пульта із записом зміни стану борту та перевірте синхронізацію часу. Наприклад, для чотирьох виданих команд потрібні чотири записи про видачу.', 'Match issued controller commands with onboard state changes and check time synchronisation. Four issued commands require four issue records.'),
    ('override_rate_.*', 'rate', 'Вкажіть частоту потоку з налаштувань передавача. Наприклад, інтервал 400 мс відповідає 2,5 Гц.', 'Read the configured stream rate from the transmitter. A 400 ms interval corresponds to 2.5 Hz.'),
    ('log_sail_choice|show_sail|block_sora', '7', 'Виберіть розрахунок із кінцевого GRC й залишкового ARC або перенесіть рівень із оцінки операції, наприклад SAIL III. Для ручного вибору вкажіть підставу.', 'Use the result from final GRC and residual ARC or enter the level from the operation assessment, e.g. SAIL III. Cite the basis for manual selection.'),
    ('assurance_.*|assurance_panel|mission_requirements_panel', 'c2', 'Звірте джерело з обраним SAIL і комплектацією. Наприклад, для SAIL IV запишіть номер DVR, редакцію й пункт, який охоплює канал.', 'Check the reference against the SAIL and equipment. For SAIL IV, for example, record the DVR number, revision and applicable link section.'),
    ('recording_conditions_panel|block_recording|stream_panel', 'trial', 'Опишіть сеанс і потік, наприклад повідомлення координат борт → земля під час підходу. Збережіть вихідний файл даних і часові межі.', 'Identify the session and stream, e.g. aircraft position updates on approach. Retain the original log and segment times.'),
    ('additional_panel|block_analysis', 'engineering', 'Оберіть умови технічного тесту. Наприклад, звірте очікувану частоту з конфігурацією передавача перед розрахунком.', 'Choose the technical test conditions. For example, check the expected rate against the transmitter configuration before calculating.'),
    ('review_panel|block_report', 'hash', 'Звірте файл, часовий інтервал і підстави висновку. Наприклад, порівняйте SHA-256 із контрольним примірником файла.', 'Review the file, time window and supporting evidence. For example compare SHA-256 with the retained recording.'),
    ('group_indication', 'c2', 'Звірте опис індикатора в інструкції до вашого пульта. Наприклад, для перевірки часу збережіть відео появи попередження.', 'Check the indicator in the controller manual. To evaluate timing, for example, retain a recording of the alert.'),
    ('references_panel|manual_reference|pilot_indication', 'c2', 'Укажіть, де знайти доказ для вашої конфігурації, наприклад інструкцію пульта, редакцію та сторінку індикації.', 'Identify the evidence for your equipment, e.g. controller manual, revision and indication page.'),
    ('group_ground|igrc_.*_scope', '2', 'За картою визначте межі всієї зони наземного ризику. Наприклад, перевірте, чи охоплено буфер.', 'Identify the entire ground risk footprint on the map, including the buffer.'),
    ('group_air', '4', 'Звірте повітряний простір на маршруті, наприклад клас і висоти на ділянці підходу.', 'Check the airspace along the route, e.g. airspace class and altitude on approach.'),
    ('group_tactical', '6', 'Оберіть режим оцінюваної ділянки, наприклад BVLOS зі спостерігачем, і вкажіть відповідну процедуру.', 'Select the operating mode on the segment, e.g. BVLOS with an airspace observer, and identify the procedure.'),
    ('block_mission', '1', 'Почніть із завдання, країни й маршруту, наприклад доставка зі складу на судно.', 'Start with the objective, country and route, e.g. delivery from a warehouse to a ship.'),
    ('block_equipment', '1', 'Звірте комплектацію, наприклад модель пульта та антени, з обладнанням випробування.', 'Compare the planned equipment with the test configuration, e.g. controller model and antennas.'),
    ('block_file', 'ui', 'Відкрийте збережений JSON, наприклад 02_delivery_slow.json, і відновіть поля. Потім у блоці «Дані зв’язку» виберіть відповідний файл CSV.', 'Open the saved JSON, e.g. 02_delivery_slow.json, and restore the fields. Then select its matching CSV.'),
    ("lang_select", "ui",
     "Оберіть мову форми й підказок, наприклад українську.",
     "Choose the language for the form and its help, e.g. Ukrainian."),
    ("project_upload_.*", "ui",
     "Виберіть раніше збережений JSON місії, наприклад mission.json. Файл CSV із даними зв’язку додається окремо.",
     "Select an exported mission JSON, e.g. mission.json. Upload the recording separately."),
    ("csv_uploader_.*", "csv",
     "Виберіть один файл даних зв’язку. Для перевірки надходження повідомлень підійде synthetic_c2_stable.csv. Обов’язкові колонки наведено в довідці під завантаженням.",
     "Choose one link log. For message delivery try synthetic_c2_stable.csv. Required columns are listed under the upload."),
    ("mission_objective", "1",
     "Опишіть результат польоту, наприклад доставку комутатора на судно. Якщо в старій картці тут також було питання про зв’язок, його можна перенести в наступне поле.",
     "Describe the purpose of the flight, e.g. delivering a switch to a ship. If an older card includes a link question here, you may move it to the next field."),
    ("mission_c2_question", "c2",
     "Вкажіть, що хочете з’ясувати про зв’язок під час цієї операції. Наприклад, чи переривалася телеметрія під час підходу до палуби. Це поле можна пропустити.",
     "Enter a link question about this operation, e.g. whether telemetry was interrupted on approach to the deck. You may leave this blank."),
    ("mission_registered_(choice|custom|group)", "reg",
     "Звірте країну з документом реєстрації оператора. Наприклад, для польського оператора введіть Польщу навіть при польоті в іншій країні.",
     "Use the operator registration certificate. For example, select Poland for a Polish operator flying abroad."),
    ("mission_country_(choice|custom|group)", "cross",
     "Вкажіть країну фактичного польоту. Для доставки в Роттердамі – Нідерланди. Якщо її немає у списку, введіть повну назву.",
     "Identify the country where the flight takes place. For Rotterdam select the Netherlands. Type the full name if missing."),
    ("(mission_conditions|fields_route)", "1",
     "Опишіть місце та умови, які впливають на політ. Наприклад: від берегового складу до палуби, вдень, порт працює.",
     "Describe where and under what conditions you will fly. Example: depot to deck in daylight in an active port."),
    ("mission_distance_km", "1",
     "Виміряйте на плані довжину маршруту в один бік. Наприклад, 500 м введіть як 0,5 км. Це опис місії; межі наземної зони задаються окремо.",
     "Measure the one-way route on the plan. Enter 500 m as 0.5 km. The ground footprint is assessed separately."),
    ("mission_visual_contact", "6",
     "Чи бачить пілот саму БАС протягом усього маршруту? Наприклад, якщо будівля закриває борт на одній ділянці, виберіть «Ні».",
     "Can the pilot see the aircraft throughout? If a building hides it on one segment, choose No."),
    ("mission_aircraft_(choice|custom)", "1",
     "Звірте модель із табличкою борту або специфікацією. Наприклад, DJI FlyCart 30. Для власної збірки запишіть її позначення.",
     "Copy the aircraft model from its nameplate or specifications, e.g. DJI FlyCart 30. Identify a custom build by its own designation."),
    ("mission_kit_.*_configuration", "c2",
     "Звірте встановлений комплект. Наприклад, один RC Plus або комплект із двома пультами. Для іншого поєднання виберіть ручне введення.",
     "Identify the installed kit, e.g. one RC Plus or a dual-controller kit. Select custom for a different combination."),
    ("mission_kit_.*_description", "c2",
     "Дайте відмінній комплектації впізнавану назву, наприклад «другий наземний пульт». Нижче вкажіть її компоненти.",
     "Give the custom kit a recognisable name, e.g. second ground controller, then identify the components."),
    ("mission_kit_.*_radio", "c2",
     "Вкажіть модель встановленого радіомодуля з паспорта або маркування. Наприклад, для власного комплекту перепишіть модель передавача дослівно.",
     "Copy the installed radio model from its label or datasheet, e.g. the transmitter part number on a custom kit."),
    ("mission_kit_.*_controller", "c2",
     "Вкажіть наземний пристрій, на якому пілот керує БАС і бачить індикацію. Приклад: DJI RC Plus.",
     "Identify the ground device used for control and indications, e.g. DJI RC Plus."),
    ("mission_kit_.*_custom_antennas", "c2",
     "Перепишіть модель антени й позначте, де вона встановлена. Приклад запису: «наземна антена – [модель з етикетки]».",
     "Identify the antenna and installation side, e.g. ground antenna followed by its model number."),
    ("mission_kit_.*_antennas", "c2",
     "Оберіть фактично встановлений комплект. Якщо замінено хоча б наземну антену, оберіть «Інші антени» та опишіть заміну.",
     "Select the installed antenna set. For a replacement ground antenna choose Other and identify it."),
    ("mission_note_.*", "1",
     "Зазначте особливість конфігурації, важливу при порівнянні записів. Наприклад: під час тесту працював лише перший пульт.",
     "Record a configuration detail relevant to comparison, e.g. only the first controller was active during the test."),
    ("sail_data_origin", "7", "Вкажіть, чи належать вихідні дані саме цій операції. Для GRC зазначте карту зони та джерело густоти або план контролю доступу. Для ARC зазначте аеронавігаційне джерело для місця, висоти й дати польоту. Якщо походження даних ще невідоме, оберіть «Походження не уточнено».", "Indicate whether the inputs belong to this operation. For GRC, identify the area map and population source or access control plan. For ARC, cite the aeronautical source for the location, altitude and flight date. Select “Origin unspecified” if the source is unknown."),
    ("sail_airspace_reference", "7", "Укажіть видавця, назву карти або розділ AIP, редакцію та охоплені висоти. Це джерело відповідей для визначення iARC.", "Cite the publisher, chart or AIP section, edition and altitude coverage used for the iARC answers."),
    ("sail_input_mode", "7",
     "Оберіть розрахунок за кінцевим GRC і залишковим ARC або перенесіть рівень з оцінки оператора. Приклад: використати розрахунок після заповнення обох класів.",
     "Use the matrix after supplying final GRC and residual ARC, or enter a level from the operator’s assessment."),
    ("operation_sail", "7",
     "Перенесіть рівень I–VI з оцінки конкретної операції. Наприклад, IV – лише коли саме IV вказано у вашій оцінці; додайте її реквізити.",
     "Copy I–VI from this operation’s assessment. Enter IV only if the cited assessment states IV."),
    ("c2_requirement_(choices|picker_.*)", "c2", "Оберіть приклад, що стосується етапу вашої місії. Можна поєднати приклад із власною вимогою.", "Select an example relevant to a mission phase. Examples can be combined with an operator requirement."),
    ("sail_override_reason", "c2", "Вкажіть редакцію оцінки та пункт, де встановлено інший SAIL. Перевірте, що умови місії збігаються.", "Cite the assessment revision and section establishing the other SAIL. Check that mission conditions match."),
    ("lost_link_manual", "c2", "Знайдіть у керівництві вашої версії БАС опис повної втрати C2, запишіть сторінку й передбачену поведінку.", "Find the lost-link behaviour for this aircraft version and cite the page."),
    ("lost_link_setting", "c2", "Звірте налаштування на конкретній БАС. Вкажіть версію ПЗ та дату або посилання на знімок налаштувань.", "Check this aircraft's configuration. Cite its software version and a dated configuration record."),
    ("lost_link_crew", "c2", "Вкажіть пункт експлуатаційної процедури, відповідальну особу й застосовний етап місії.", "Cite the operations procedure section, responsible person and applicable mission phase."),
    ("c2_requirement_review_.*", "c2", "Перенесіть дані з протоколу перевірки: хто звірив документ, редакцію, дату, предмет та результат. Вкажіть пункт протоколу. Заповнюйте за наявності запису.", "Cite an existing review record, its author, date, scope, revision checked and outcome."),
    ("c2_requirement_scope_.*", "c2", "Вкажіть, яку комплектацію, версію або ділянку охоплює доказ. Наприклад, перевірено тільки наземний етап.", "Identify the configuration, version or segment covered. For example, ground phase only."),
    ("c2_requirement_text", "c2", "Опишіть функцію зв’язку, умови та перевірний результат. У звіті джерело буде позначено «Введено оператором».", "Describe the link function, conditions and verifiable outcome. The report labels this as operator-entered."),
    ("c2_requirement_evidence_.*", "c2", "Вкажіть матеріал, у якому можна перевірити виконання вимоги, наприклад пункт процедури або позначку часу у протоколі випробування.", "Identify evidence that can be inspected, for example a procedure section or an event timestamp in a test record."),
    ("c2_requirement_basis_.*", "c2", "Вкажіть документ, редакцію, пункт та ділянку місії, якої стосується вимога. Якщо підстава невідома, залиште поле порожнім.", "Provide the document, revision, section and relevant mission phase. Leave blank if the basis is unknown."),
    ("sora_reference", "7",
     "Вкажіть документ, редакцію та пункт із рівнем SAIL. Приклад оформлення: «Оцінка операції, ред. 2, крок 7».",
     "Cite the assessment, revision and section reporting SAIL, e.g. operation assessment, revision 2, step 7."),
    ("alert_evidence_types", "c2",
     "Позначте матеріали, які маєте: наприклад, інструкцію з описом попередження. Час появи можна перевірити за записом події та пульта на спільній шкалі.",
     "Select the available evidence, e.g. a manual describing an alert. Timing requires the event and controller display on a common timeline."),
    ("oso06_review_.*", "c2",
     "Оберіть матеріал для звірки з показаним рівнем строгості. Наприклад, для Low перевірте опис індикатора та попередження у керівництві.",
     "Choose evidence to review at the displayed robustness level. For Low, for example, check the indication and warning in the manual."),
    ("indication_mode_.*", "c2",
     "Виберіть опис виробника для сумісної комплектації або ручний ввід, наприклад при іншому пульті чи версії ПЗ.",
     "Select the manufacturer description for a matching configuration or use manual entry, e.g. for different controller software."),
    ("indication_reference_.*", "c2",
     "Наведіть інструкцію, версію і сторінку для вашого пульта. Приклад: DJI FlyCart 30 User Manual v1.1, с. 22.",
     "Cite the manual, revision and page for the controller, e.g. DJI FlyCart 30 User Manual v1.1, p. 22."),
    ("indication_text_.*", "c2",
     "Опишіть видимий або звуковий сигнал та умову його появи. Наприклад, DJI Pilot 2 показує повідомлення при слабкому сигналі передачі на FlyCart 30.",
     "Describe the indication and trigger, e.g. on FlyCart 30, DJI Pilot 2 displays a weak transmission signal prompt."),
    ("monitoring_procedure", "c2",
     "Вкажіть власну процедуру екіпажу, відповідальну особу та пункт про реакцію. Наприклад: «Керівництво оператора, §4.2, контроль зв’язку на підході».",
     "Cite the crew procedure identifying responsibilities and response, e.g. Operations Manual §4.2, link monitoring on approach."),
    ("alert_limit_ms", "c2",
     "Перенесіть документовану межу часу від визначеної події до індикації. Наприклад, 1 с у вашій вимозі вводиться як 1000 мс. Це приклад одиниць.",
     "Copy the documented time limit from a defined event to the alert. A 1 s limit in your requirement is entered as 1000 ms; this illustrates units."),
    ("alert_limit_source", "c2",
     "Назвіть документ і пункт, що обґрунтовують межу для цієї події. Приклад оформлення: «Вимоги операції, ред. 3, C2-04».",
     "Cite the requirement and rationale for this event, e.g. Operation requirements, rev. 3, C2-04."),
    ("igrc_.*_spec_mode", "2",
     "Звірте комплектацію зі специфікацією. Наприклад, при іншому вантажі перевірте фактичну злітну масу і за потреби введіть свої дані.",
     "Compare the installed configuration with the specification. A payload change may require a manual mass entry."),
    ("igrc_.*_type", "2",
     "Вкажіть конструкцію саме цієї БАС. Наприклад, один мультикоптер; для іншого типу врахуйте межі автоматичної оцінки.",
     "Identify the aircraft type, e.g. a single multirotor. Check the scope of the automatic assessment for other types."),
    ("igrc_.*_mass_g", "2",
     "Врахуйте борт, батареї, вантаж і обладнання. Приклад перерахунку: 12 кг = 12 000 г. Використайте дані саме запланованої комплектації.",
     "Include aircraft, batteries, payload and equipment. For example, 12 kg is 12,000 g. Use the planned configuration."),
    ("igrc_.*_dimension", "2",
     "Знайдіть максимальний характерний габарит у документації. Для мультикоптера врахуйте кінці лопатей; 250 см введіть як 2,5 м.",
     "Find the maximum characteristic dimension, including blade tips for a multirotor. Enter 250 cm as 2.5 m."),
    ("igrc_.*_speed", "2",
     "Перевірте максимальну командну повітряну швидкість у документації БАС. Наприклад, 72 км/год = 20 м/с. Крейсерська швидкість маршруту має інше призначення.",
     "Look up maximum commanded airspeed. For example, 72 km/h equals 20 m/s. Planned cruise speed describes a different quantity."),
    ("igrc_assembly", "2",
     "З’ясуйте, чи планується політ над скупченням людей, наприклад щільним натовпом на заході. Використайте план території та умови у час польоту.",
     "Check for assemblies of people, e.g. a dense crowd at an event. Review the site and its use at the planned time."),
    ("igrc_area", "2",
     "Перевірте всю зону разом із наземним буфером. Наприклад, якщо вона охоплює доступну набережну, потрібні дані про густоту.",
     "Check the entire footprint including the ground buffer. A publicly accessible quay calls for density data."),
    ("igrc_density", "density",
     "Візьміть найбільшу густоту серед охоплених клітинок. Приклад: 12 людей у клітинці 100 × 100 м = 1 200 осіб/км². За відсутності даних залиште поле порожнім.",
     "Use the highest density among intersecting cells. Example: 12 people in 100 × 100 m equals 1,200 people/km². Leave blank if unknown."),
    ("igrc_ground_source", "2",
     "Для густоти вкажіть карту, видавця, рік і клітинку з максимумом. Для контрольованої території – схему меж і план доступу, наприклад «План полігона, додаток Б».",
     "For density cite the layer, publisher, year and highest cell. For a controlled area cite boundaries and the access plan, e.g. Test site plan, annex B."),
    ("igrc_.*_source", "2",
     "Вкажіть документ для введених характеристик: наприклад, назву специфікації, редакцію й сторінку з габаритом. Для виміру додайте протокол.",
     "Cite the specification, revision and page with the dimension, or the measurement record for a measured value."),
    ("grc_mode", "3",
     "Якщо зниження не заявлено, кінцевий GRC дорівнює iGRC. Приклад: iGRC 4 залишається GRC 4. Для заявленого зниження вкажіть документовану оцінку.",
     "Without a reduction claim, iGRC 4 remains final GRC 4. Cite the assessment for a claimed reduction."),
    ("grc_example", "3",
     "Позначте захід з оцінки, наприклад M1(B) для обґрунтованого операційного обмеження. Клас береться з документованого обґрунтування.",
     "Identify the assessed measure, e.g. M1(B) for a substantiated operational restriction. Take the class from the documented assessment."),
    ("grc_reported_.*", "3",
     "Перенесіть кінцевий клас, отриманий для цієї операції після заявлених заходів. Наприклад, введіть 3, якщо в оцінці обґрунтовано GRC 3.",
     "Copy the final class after the assessed mitigations, e.g. 3 when the assessment substantiates GRC 3."),
    ("grc_reference_.*", "3",
     "Наведіть редакцію і пункт оцінки, де показано вихідний клас, мітигацію і кінцевий клас. Приклад: «Оцінка, ред. 2, табл. заходів».",
     "Cite the section connecting initial class, mitigation and final class, e.g. assessment rev. 2, mitigation table."),
    ("iarc_official_map", "4",
     "Перевірте сайт авіаційного органу або провайдера аеронавігації. Наприклад, шар має охоплювати ваші висоти й містити саме початковий ARC.",
     "Check the authority or ANSP map. For example, verify the layer covers your altitude and gives initial ARC."),
    ("iarc_map_class", "4",
     "Перепишіть початковий клас з легенди офіційного шару для цього об’єму. Приклад позначення: ARC-c.",
     "Copy the initial class from the official layer legend for this volume, e.g. ARC-c."),
    ("iarc_source", "4",
     "Запишіть видавця карти, назву шару, редакцію і висоти. Приклад: «[провайдер], шар initial ARC, ред. [дата], [діапазон]».",
     "Record publisher, layer, revision and altitudes, e.g. provider, initial ARC layer, issue date and height band."),
    ("iarc_atypical", "4",
     "Звірте ознаки нетипового повітряного простору за S.4.4.4. Наприклад, для екранованого об’єму потрібне обґрунтування саме для його меж.",
     "Check atypical airspace criteria in S.4.4.4. A shielded volume, for instance, needs justification for its exact boundaries."),
    ("iarc_above_fl600", "4",
     "Звірте запланований об’єм із ешелоном FL600. Наприклад, низьковисотний маршрут біля землі лежить нижче цієї межі.",
     "Compare the flight volume to flight level 600. A low-level surface route lies below that boundary."),
    ("iarc_aerodrome", "4",
     "Перевірте оточення аеродромів і вертодромів за актуальними аеронавігаційними даними. Наприклад, врахуйте вертодром біля пункту доставки.",
     "Review airport and heliport environments using current aeronautical data. Include, for example, a heliport near the destination."),
    ("iarc_bcd", "4",
     "Звірте клас простору на потрібній висоті в AIP країни. Наприклад, якщо для всього оцінюваного сегмента вказано клас D, оберіть «Так».",
     "Check the airspace class at operating altitude in the national AIP. For a segment entirely in class D choose Yes."),
    ("iarc_height", "4",
     "Визначте діапазон висоти для всієї ділянки. Наприклад, 100 м над землею – нижче 500 ft AGL. Для перетину меж розгляньте ділянки окремо.",
     "Determine the band for the whole segment. For example, 100 m above ground is below 500 ft AGL. Assess crossings separately."),
    ("iarc_tmz_.*", "4",
     "За картою та AIP перевірте, чи лежить об’єм у TMZ або Mode C veil. Наприклад, перевірте і горизонтальну межу, і нижню висоту шару.",
     "Check both lateral and vertical limits of the published TMZ or Mode C veil against the volume."),
    ("iarc_controlled_.*", "4",
     "Визначте, чи контрольований простір на висоті польоту. Наприклад, шар над маршрутом може починатися вище запланованого об’єму.",
     "Check control status at flight altitude. An overlying controlled layer may start above the planned volume."),
    ("iarc_urban_.*", "4",
     "Охарактеризуйте місцевість під оцінюваною ділянкою. Наприклад, міський та сільський сегменти маршруту можуть потребувати окремих відповідей.",
     "Characterise the area below the segment. For example, urban and rural portions may need separate answers."),
    ("residual_basis", "5",
     "Оберіть підставу кінцевого класу повітряного ризику. Наприклад, якщо зниження не заявляєте, залиште початковий ARC.",
     "Choose the basis for residual air risk. For example, retain the initial ARC when claiming no reduction."),
    ("residual_example", "5",
     "Виберіть фактично оцінене обмеження. Наприклад, часовий інтервал має підтверджуватися даними про рух саме у цей час і в цьому об’ємі.",
     "Identify the assessed restriction. For a time window cite traffic evidence for that time and volume."),
    ("residual_class_.*", "5",
     "Перенесіть клас із джерела для цієї ділянки, наприклад ARC-b із відповідного шару residual ARC. Перевірте тип шару.",
     "Copy the class for the assessed volume, e.g. ARC-b from an applicable residual ARC layer. Verify the layer type."),
    ("residual_ref_.*", "5",
     "Вкажіть версію документа і пункт або назву офіційного шару. Наприклад, додайте дату редакції карти та її висотний діапазон.",
     "Cite the document revision and section or the official layer. Include, for example, map revision and altitude band."),
    ("tactical_mode", "6",
     "Оберіть спосіб спостереження за рухом під час польоту. Наприклад, для ділянки BVLOS зі спостерігачами підготуйте схему їх розміщення і зв’язку.",
     "Select how traffic is monitored during flight. For BVLOS with observers, prepare their positions and communication procedure."),
    ("tactical_ref_.*", "6",
     "Назвіть процедуру чи доказ для обраного режиму, наприклад «Процедура спостерігача, ред. 2, §3 – передача повідомлення пілоту».",
     "Cite evidence for the chosen mode, e.g. Observer procedure rev. 2 §3 on notifying the pilot."),
    ("recording_.*_conditions", "c2",
     "Вкажіть, яку ділянку й умови охопив запис. Наприклад: підхід до точки приймання, пряма видимість. Для генератора напишіть «синтетичний тест».",
     "Describe the recorded segment and conditions, e.g. approach in direct view. Label a generated file as a synthetic test."),
    ("recording_.*_note", "c2",
     "Наведіть джерело відомостей та прогалини. Наприклад: «Запис випробування №2; час посадки невідомий».",
     "Cite the test record and uncertainties, e.g. Test log 2, landing time unknown."),
    ("recording_.*_pilot_observation", "c2",
     "Вкажіть запис екрана та часову позначку появи попередження. Приклад: «Відео тесту №3, 00:42.1, повідомлення на екрані».",
     "Identify the controller recording and alert timestamp, e.g. Test video 3 at 00:42.1, on-screen prompt."),
    ("recording_.*_alert_ms", "c2",
     "На спільній часовій шкалі відніміть час події від часу попередження. Приклад: 10,35 − 10,00 с = 350 мс. Якщо подію не записано, залиште порожнім.",
     "Subtract event time from alert time on a shared timeline. Example: 10.35 − 10.00 s = 350 ms. Leave blank without matching observations."),
    ("recording_.*_stream", "stream",
     "Опишіть, які саме повідомлення представляють рядки CSV, у якому напрямку вони йдуть і звідки взято назву. Наприклад, «GLOBAL_POSITION_INT, борт → наземна станція», якщо ви відібрали саме ці повідомлення MAVLink. Назва потрібна для тлумачення частоти й пропусків.",
     "Identify which messages each row represents, their direction and the source of the name. For a MAVLink stream filtered to that type, enter “GLOBAL_POSITION_INT, aircraft to ground station”. This identifies the population used for rate and gap checks."),
    ("recording_.*_rate_source", "rate",
     "Вкажіть, де задано очікуваний інтервал. Вкажіть параметр передавача або пункт протоколу, де задано період повідомлень цього типу. У MAVLink інтервал команди SET_MESSAGE_INTERVAL задається у мікросекундах.",
     "Cite the configured interval. Identify the transmitter setting or protocol section that defines the interval for this message type. MAVLink SET_MESSAGE_INTERVAL uses microseconds."),
    ("recording_.*_sequence", "seq",
     "З’ясуйте, кому належить лічильник seq_id. Перевірте за документацією джерела, які повідомлення збільшують лічильник. У MAVLink лічильник пакетів може охоплювати кілька типів повідомлень; прогалина після фільтрації типу сама по собі не доводить втрату.",
     "Identify the counter’s scope. Check the source documentation for the messages that increment the counter. A MAVLink packet counter can span message types, so gaps after filtering a type alone do not establish loss."),
    ("test_profile", "engineering",
     "Виберіть набір інженерних умов порівняння або власні значення. У прикладах стабільного та погіршеного зв’язку поріг L₉₅ становить 1000 мс, а очікувана частота повідомлень – 2,5 Гц. Для своєї місії вкажіть підставу вибору цих значень.",
     "Select engineering comparison settings or enter your own. The stable and degraded link examples use a L₉₅ limit of 1000 ms and an expected message rate of 2.5 Hz. Give the basis for the values used for your mission."),
    (r"(?:(?:pick|manual)_\d+_)?(?:custom_delay_ms|override_delay_.*)", "packet_method",
     "Візьміть поріг із методики перевірки. Наприклад, виміряний L₉₅ 600 мс перевищує межу 500 мс і вкладається в межу 1000 мс. Сам L₉₅ в обох випадках дорівнює 600 мс. Інше значення можна ввести вручну.",
     "Use the limit in the test procedure. A measured L₉₅ of 600 ms exceeds a 500 ms limit and meets a 1000 ms limit. The measured L₉₅ is 600 ms in both cases. Select Other value to enter a custom limit."),
    (r"(?:(?:pick|manual)_\d+_)?(?:custom_rate_hz|override_rate_.*)", "rate",
     "Виберіть частоту надсилання повідомлень цього потоку або введіть власну. За інтервалу 400 мс частота становить 2,5 Гц. У MAVLink це 400 000 мкс. У блоці потоку вкажіть налаштування чи протокол, звідки взято інтервал.",
     "Select the sending rate for this message stream or enter your own. A 400 ms interval corresponds to 2.5 Hz, or an interval of 400,000 µs in MAVLink. Cite the configuration or test protocol under Message stream."),
    (r"(?:(?:pick|manual)_\d+_)?recording_gap_s", "packet_method",
     "Візьміть межу з методики тесту. За межі 1 с бортовий інтервал 1,6 с зараховується до перерв повністю. За межі 1,6 с або 2 с він дає 0 с перерви. Наземні оновлення перевіряють за мітками приймання.",
     "Use the threshold from the test procedure. At a 1 s threshold, an onboard interval of 1.6 s counts in full as a gap. At a threshold of 1.6 s or 2 s it contributes zero gap time. Use receive timestamps to assess ground updates."),
    ("recording_gap_reference", "packet_method",
     "Запишіть, звідки взято межу бортового інтервалу. Вкажіть назву плану випробувань, редакцію та пункт. Без посилання звіт позначить межу як інженерну умову тесту.",
     "Record the basis for the onboard interval threshold. Identify the test plan, revision and section. With no reference, the report labels the threshold as an engineering test condition."),
    ("gnss_mode", "gnss",
     "Звірте режим навігації із записом приймача; наприклад, RTK лише для ділянки з відповідною фіксацією. Діапазон у профілі є припущенням моделі.",
     "Check the fix reported by the receiver. Use RTK only for a segment with that fix. Profile ranges are modelling assumptions."),
    ("mc_seed", "seed",
     "Для повторення симуляції з тими самими входами збережіть початкове число, наприклад 42. Воно керує генератором випадкових чисел.",
     "Keep the random seed, e.g. 42, to repeat a simulation with unchanged inputs and implementation."),
    ("reviewer", "ui",
     "Вкажіть того, хто фактично перевірив технічний звіт, наприклад ім’я відповідального інженера.",
     "Identify the actual technical reviewer, e.g. the responsible engineer’s name."),
    ("review_notes", "ui",
     "Зафіксуйте обмеження висновку. Приклад: «Синтетичний тест; час попередження на пульті не вимірювався».",
     "Record limitations, e.g. synthetic test; controller alert timing was not measured."),
    ("review_norms", "c2",
     "Позначте після звірки редакцій та застосовності джерел до цієї операції. Приклад: перевірено охоплення оцінки C2 для обраної конфігурації.",
     "Tick after checking source revisions and applicability, e.g. C2 evidence coverage for the chosen configuration."),
    ("review_window", "hash",
     "Звірте інтервал аналізу та відбиток SHA-256 із вихідним файлом. Наприклад, порівняйте хеш повторно отриманої копії перед підписанням звіту.",
     "Check the interval and original file digest, e.g. compare the SHA-256 of a second copy before signing."),
    ("review_seed", "seed",
     "Позначте після перевірки відтворюваності. Наприклад, повторіть розрахунок із тим самим файлом, параметрами і seed 42.",
     "Tick after checking reproducibility, e.g. repeat with the same file, parameters and seed 42."),
]


def show_field_guide(ua, mission):
    common = "https://mavlink.io/en/messages/common.html"
    eurlex = "https://eur-lex.europa.eu/eli/reg_impl/2019/947/oj/eng"
    steps = {1: "S.4.1", 2: "S.4.2", 3: "S.4.3", 4: "S.4.4", 5: "S.4.5", 6: "S.4.6", 7: "S.4.7"}
    sources = {str(n): [(f"EASA · AMC1 Article 11 · {section}", sora_step_url(n))] for n, section in steps.items()}
    oso = ("EASA · Annex E · OSO №06", ANNEX_E)
    sources.update({
        "reg": [("EU 2019/947 · Art. 14", eurlex + "#art_14")],
        "cross": [("EU 2019/947 · Art. 13", eurlex + "#art_13")],
        "density": sources["2"] + [("EASA · Population density", "https://www.easa.europa.eu/en/domains/drones-air-mobility/operating-drone/statistical-population-density-easa-member-states")],
        "c2": [oso],
        "ground_rx": [("Mission Planner · Telemetry Logs", "https://ardupilot.org/planner/docs/mission-planner-telemetry-logs.html")],
        "engineering": [oso],
        "packet_method": [("Методика пакетного тесту" if ua else "Packet test method", "https://github.com/MaxAweri/uspace-c2-validator_v2/blob/main/docs/method.md#packet-settings"), oso],
        "trial": [oso, ("Mission Planner · Telemetry Logs", "https://ardupilot.org/planner/docs/mission-planner-telemetry-logs.html")],
        "zone": [("EU 2021/664 · Articles 3, 6, 8", "https://eur-lex.europa.eu/eli/reg_impl/2021/664/2026-02-22/eng")],
        "moc_scope": [("EASA · SAIL III · MoC OSO #06 · p. 10", "https://www.easa.europa.eu/en/downloads/140814/en")],
        "timing": [("EASA · Final SAIL III MoC OSO 06 · p. 14", "https://www.easa.europa.eu/en/downloads/140814/en")],
        "stream": [("MAVLink · GLOBAL_POSITION_INT", common + "#GLOBAL_POSITION_INT"), oso],
        "rate": [("MAVLink · MAV_CMD_SET_MESSAGE_INTERVAL", common + "#MAV_CMD_SET_MESSAGE_INTERVAL"), oso],
        "seq": [("MAVLink · Packet serialization", "https://mavlink.io/en/guide/serialization.html")],
        "gnss": [("MAVLink · GPS_FIX_TYPE", common + "#GPS_FIX_TYPE")],
        "seed": [("NumPy · Generator", "https://numpy.org/doc/stable/reference/random/generator.html")],
        "hash": [("NIST · FIPS 180-4", "https://doi.org/10.6028/NIST.FIPS.180-4")],
        "csv": [("IETF · RFC 4180", "https://www.rfc-editor.org/rfc/rfc4180")],
        "ui": [],
    })
    types = {
        "ui": ("Організаційне поле програми.", "Application workflow field."),
        "packet_method": ("Числову умову задає методика тесту. OSO №06 пояснює регуляторний контекст.", "The test procedure supplies the numerical criterion. OSO #06 provides the regulatory context."),
        "ground_rx": ("Першоджерело описує наземний запис. Межу задає методика випробування.","The source describes ground logging. The test procedure supplies the limit."),
        "engineering": ("Інженерний параметр тесту. OSO №06 пояснює контекст доказу; числову межу обґрунтовує оператор.", "Engineering test parameter. OSO #06 provides evidence context; the operator substantiates the numerical limit."),
        "csv": ("Blackbox використовує заголовки декодера. Для парних міток повідомлень застосовується пакетний формат валідатора. RFC описує синтаксис CSV.", "Blackbox uses decoder field names. Paired message timestamps use the validator’s packet schema. The RFC describes CSV syntax."),
        "stream": ("Технічний опис потоку. Назву задає автор запису; OSO №06 дає контекст оцінки C2.", "Technical stream identification. The recording author supplies the name; OSO #06 gives the C2 assessment context."),
        "rate": ("Технічний параметр потоку. Частоту встановлюють у конфігурації або в умовах тесту.", "Technical stream setting. The rate comes from the configuration or test design."),
    }
    technical = ("Технічне першоджерело для цього параметра.", "Technical reference for this parameter.")
    model = mission["equipment"]["aircraft"]
    docs = INDICATIONS.get(model) if mission["equipment_preset_source"] else None
    guides = []
    for pattern, source, uk, en in GUIDES:
        links = sources[source]
        if docs and pattern.startswith(("indication_", "alert_evidence")):
            links = [(docs[0], docs[1]), *links]
        if mission["equipment_preset_source"] and pattern.startswith(("mission_aircraft", "mission_kit")):
            links = [("DJI · " + model, mission["equipment_preset_source"]), *links]
        kind = types.get(source, technical if source in ("gnss", "seed", "hash", "seq") else ("Регуляторний контекст", "Regulatory context"))
        guides.append([pattern, uk if ua else en, kind[0 if ua else 1], links])
    component = st.components.v2.component(
        "sidebar_field_guide",
        html="<aside hidden aria-live='polite'><strong></strong><p></p><small></small><nav></nav></aside>",
        css="aside { background:color-mix(in srgb, #508acf 12%, transparent); padding:.8rem 1rem; border:1px solid #8393a6; border-radius:.5rem; } p { margin:.4rem 0; } nav a { display:inline-block; margin:.35rem 1rem 0 0; }",
        js="""export default function({parentElement, data}) {
            const box = parentElement.querySelector('aside');
            const guides = data.guides.map(([key, ...rest]) => [new RegExp('^(?:' + key + ')$'), ...rest]);
            let marked;
            function clear() {
                if (marked) marked.style.removeProperty('background-color');
                marked = null;
                box.hidden = true;
            }
            function show(target) {
                const header = target?.closest('summary');
                const field = header ? header.closest('[class*="st-key-"]') : target?.closest('.stElementContainer[class*="st-key-"]');
                if (!target?.closest('[data-testid="stSidebar"]')) return;
                if (!field) { clear(); return; }
                const key = Array.from(field.classList).find(s => s.startsWith('st-key-'))?.slice(7);
                const guide = guides.find(([regex]) => regex.test(key));
                clear();
                if (!guide) return;
                marked = header || field;
                marked.style.backgroundColor = 'color-mix(in srgb, #508acf 12%, transparent)';
                const [, text, kind, links] = guide;
                const label = field.querySelector('[data-testid="stWidgetLabel"] p, label p');
                const input = field.querySelector('[aria-label]');
                box.querySelector('strong').textContent = header?.querySelector('p')?.textContent || label?.textContent || input?.getAttribute('aria-label') || '';
                box.querySelector('p').textContent = text;
                box.querySelector('small').textContent = kind;
                box.querySelector('nav').replaceChildren(...links.map(([title, url]) => {
                    const a = document.createElement('a');
                    a.textContent = title;
                    a.href = url;
                    a.target = '_blank';
                    a.rel = 'noopener noreferrer';
                    return a;
                }));
                box.hidden = false;
            }
            function focus(event) { show(event.target); }
            document.addEventListener('focusin', focus);
            document.addEventListener('pointerdown', focus);
            const remembered = data.group && document.querySelector('.st-key-' + data.group + ' summary');
            const active = document.activeElement;
            show(active?.closest('[data-testid="stSidebar"]') ? active : remembered);
            return () => {
                clear();
                document.removeEventListener('focusin', focus);
                document.removeEventListener('pointerdown', focus);
            };
        }""",
    )
    group = st.session_state.get("mission_help") if st.session_state.get("active_block") == "mission" else None
    component(data={"guides": guides, "group": group}, key="field_guide")
