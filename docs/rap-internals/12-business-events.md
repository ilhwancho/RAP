# 12. RAP Business Event 발행·처리 시점

## 결론
- **발행**(`RAISE ENTITY EVENT`)은 save sequence **안**, late save phase(보통 `save_modified`)에서 한다.
- **핸들러 실행**(`FOR ENTITY EVENT`)은 COMMIT **이후**, 별도 세션·별도 RAP 트랜잭션에서 비동기로 된다.

```
finalize → check_before_save ═ point of no return ═ adjust_numbers → save(save_modified)
                                                                      └ RAISE ENTITY EVENT : bgPF 에 등록만
→ COMMIT WORK → (비동기) bgPF 가 로컬 핸들러 실행
```

## 발행 ✅
- 키워드 문서 `RAISE ENTITY EVENT`(Cloud): late save phase 의 saver 메서드에서만 가능. 아니면 런타임 오류 `BEHAVIOR_ILLEGAL_STATEMENT`.
  managed BO 는 `with additional save` + `save_modified` 권장.
- `CL_ABAP_BEHV_EVENTS=>RAISE` → `CL_RAP_EVENT_HANDLER->raise` → `CL_RAP_EVENT_MANAGER->process_event`.
  payload 가 빈 테이블이면 아무것도 안 한다 (`_has_event_payload`).

## 소비자별 처리 ✅ (`CL_RAP_EVENT_MANAGER->process_event`)
| 소비자 | 처리 | 근거 |
|---|---|---|
| 로컬 핸들러 | 핸들러마다 bgPF 프로세스 `save_for_execution( )` | `CL_RAP_EVENT_PROCESSOR_LOCAL` |
| 구독 핸들러 | 위와 같음 | `CL_RAP_EVENT_PROCESSOR_SUBSCR` |
| 외부 (event binding) | `/IWXBE/` producer `send( )` | `CL_RAP_EVENT_PROCESSOR` |
| managed event | `SRAP_EVENT_PROCESS_MANAGED` IN UPDATE TASK | `CL_RAP_EVENT_PROCESSOR_MANAGED` |
| side effect event | RAP channels client `notify( )` (웹소켓) | `CL_RAP_EVENT_PROCESSOR_EFFECT` |

- payload 는 발행 시점에 직렬화된다 (`CL_RAP_EVENT_OPERATION_LOCAL->set_event_data`). 이후 DB 가 바뀌어도 이벤트 데이터는 그대로다.

## 로컬 핸들러 ✅ (키워드 문서 `METHODS, FOR ENTITY EVENT`)
- 자기 RAP 트랜잭션에서 돌고 interaction phase 로 시작한다. DB 직접 변경은 `cl_abap_tx=>save( )` 후에 한다.
- `CX_RAP_EVENT_HDLR_ERROR_RETRY` 상속 예외를 던지면 프레임워크가 최대 3회 실행을 시도한다.

## 미확인 ⚠️
- bgPF 등록분이 COMMIT WORK 때 풀리고 ROLLBACK 이면 버려지는 것: bgRFC 일반 동작 기준 (`CL_BGMC_*` 소스·실측 미확인).
- `/IWXBE/` 외부 전송과 side effect 알림이 실제로 나가는 시점.
