# Модель состояний заявки на пропуск

## Состояния

| Код | Название | Описание |
|---|---|---|
| draft | Черновик (начальное) | Заявка создана принимающим сотрудником, но ещё не подана. |
| submitted | Подана | Заявка подана и ожидает запуска проверок системой. |
| checking | На проверке | Бюро пропусков и служба безопасности параллельно проверяют заявку. |
| on_rework | На доработке | Заявка возвращена принимающему сотруднику для исправления. |
| approved | Одобрена | Обе проверки пройдены, ожидается прибытие посетителя и выдача пропуска. |
| issued | Пропуск выдан (конечное) | Успешное завершение: пропуск выдан посетителю. |
| rejected | Отказ (конечное) | Бюро пропусков или служба безопасности отказали в пропуске. |
| expired | Закрыта по сроку (конечное) | Срок обработки истёк, заявка закрыта системой. |
| cancelled | Отменена (конечное) | Заявка отозвана принимающим сотрудником. |

## Поля параллельных веток

BPMN-ветки «Проверить дату и документы» (бюро пропусков) и «Проверить посетителя» (СБ) отражены полями
`office_result` и `security_result` (`pending` / `approved` / `rejected`). Действия веток меняют эти поля;
статус становится `approved`, когда оба поля равны `approved`. Отказ любой ветки сразу переводит заявку в `rejected`.
Поле `arrived` фиксирует подтверждение прибытия посетителя.

## Таблица переходов

| Текущее состояние | Действие | Роль | Условие перехода | Новое состояние |
|---|---|---|---|---|
| draft | submit | host | — | submitted |
| draft | cancel | host | — | cancelled |
| submitted | start_check | system | — (результаты веток сбрасываются в pending) | checking |
| submitted | cancel | host | — | cancelled |
| submitted | expire | system | наступил срок (по таймеру BPMN) | expired |
| checking | security_approve | security | office_result ≠ approved; если has_vehicle — задан vehicle_number; если visitor_count > 5 — нужен comment | checking |
| checking | security_approve | security | office_result = approved; те же условия по vehicle_number и visitor_count | approved |
| checking | office_approve | pass_office | security_result ≠ approved; visit_date ≥ сегодняшней даты | checking |
| checking | office_approve | pass_office | security_result = approved; visit_date ≥ сегодняшней даты | approved |
| checking | security_reject | security | указан comment | rejected |
| checking | office_reject | pass_office | указан comment | rejected |
| checking | request_rework | security, pass_office | указан comment | on_rework |
| checking | cancel | host | — | cancelled |
| checking | expire | system | наступил срок | expired |
| on_rework | resubmit | host | — (можно изменить поля; результаты веток сбрасываются) | submitted |
| on_rework | cancel | host | — | cancelled |
| on_rework | expire | system | наступил срок | expired |
| approved | confirm_arrival | visitor | — (arrived = true) | approved |
| approved | issue | pass_office | arrived = true | issued |
| approved | cancel | host | — | cancelled |
| approved | expire | system | наступил срок (посетитель не прибыл) | expired |

Роли: host — принимающий сотрудник, pass_office — бюро пропусков, security — служба безопасности,
visitor — посетитель, system — «Система».
