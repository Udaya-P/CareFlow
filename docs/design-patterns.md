# Design patterns

CareFlow deliberately uses five design patterns. Four tell people about changes to their visits, and the Adapter connects the documentation agent to its language model.

| Pattern | Category | Implementation |
|---|---|---|
| [Observer](#observer) | Behavioral | `EventPublisher` |
| [Factory](#factory) | Creational | `NotificationFactory` |
| [Strategy](#strategy) | Behavioral | `NotificationStrategy` and two implementations |
| [Facade](#facade) | Structural | `NotificationFacade` |
| [Adapter](#adapter) | Structural | `LLMAdapter` and `OllamaAdapter` |

```mermaid
flowchart LR
    Services[Booking and queue services] --> Facade[NotificationFacade]
    Facade --> Factory[NotificationFactory]
    Factory --> Strategies[In-app or email strategy]
    Facade --> Publisher[EventPublisher]
    Publisher --> Subscribers[broadcast_events]
    Subscribers --> Channels[Channel layer and WebSockets]
```

## Observer

**Problem:** many people may be watching a queue. The code that calls a patient should not know who is connected or how to reach them.

**Implementation**

| Role | Code | File |
|---|---|---|
| Subject | `EventPublisher`, with `subscribe`, `unsubscribe` and `publish` | [publisher.py](../backend/apps/realtime/publisher.py) |
| What is observed | `Event` and `EventType` | [events.py](../backend/apps/realtime/events.py) |
| Subscriber | `broadcast_events` | [broadcast.py](../backend/apps/realtime/broadcast.py) |
| Registration | `RealtimeConfig.ready` | [apps.py](../backend/apps/realtime/apps.py) |

```mermaid
sequenceDiagram
    participant P as EventPublisher
    participant B as broadcast_events
    participant L as Channel layer (Redis)
    participant C as EventConsumer
    participant W as Browser
    Note over C,L: On connecting, each consumer joins its user's groups
    P->>P: Wait for the commit
    P->>B: events
    B->>L: group_send for each group
    L->>C: Every consumer in the group
    C->>W: Event
    W->>W: Listeners load their data again
```

The same idea appears at two levels. Inside Django, subscribers register with the publisher. Between processes, Django Channels does the publishing and subscribing: each WebSocket consumer subscribes to groups. The publisher is not a message broker. It only connects the two.

A subscriber is any function that accepts a list of events, so there is no subscriber base class. Adding another, for example for metrics, does not change the services.

**Benefits**

- Services do not know about clients, groups or Redis.
- A failing subscriber cannot affect the change that was saved, or other subscribers.
- Waiting for the commit happens in one place.

**Trade-offs**

- The effect of a change is harder to follow than a direct call.
- Subscribers run in the request, one after another, so they must be quick.
- Delivery is not guaranteed. See [real-time updates](realtime-notifications.md#what-happens-after-a-change).

## Factory

**Problem:** the facade has a channel name, such as `EMAIL`, and needs the object that delivers through it.

**Implementation:** `NotificationFactory.create(channel)` in [strategies.py](../backend/apps/notifications/strategies.py) looks the channel up in a table and returns a new strategy. An unknown channel raises `ValueError`.

```mermaid
classDiagram
    class NotificationFactory {
        +create(channel) NotificationStrategy
    }
    class NotificationStrategy {
        <<abstract>>
        +deliver(notification) bool
    }
    NotificationFactory ..> NotificationStrategy : creates
    NotificationStrategy <|-- InAppNotificationStrategy
    NotificationStrategy <|-- EmailNotificationStrategy
```

This is a **simple factory**. It is not the Factory Method pattern from the "Gang of Four" book, which lets subclasses decide what to create. Nothing here needs that.

**Benefits:** a new channel needs one class and one line in the table. The facade never names a strategy class.

**Trade-offs:** with two channels, the table could live in the facade. The factory adds one more step to read.

## Strategy

**Problem:** delivering in the application and by email are different work, but the caller should treat them the same way.

**Implementation:** all in [strategies.py](../backend/apps/notifications/strategies.py).

| Class | What `deliver` does |
|---|---|
| `NotificationStrategy` | Defines the contract: work inside the caller's transaction, and return `False` if it was already delivered this way |
| `InAppNotificationStrategy` | Saves the notification. The unique event key refuses a duplicate. |
| `EmailNotificationStrategy` | Marks the saved notification as pending and queues a Celery task after the commit. The task in [email.py](../backend/apps/notifications/email.py) sends it. |

[content.py](../backend/apps/notifications/content.py) lists the channels for each message.

**Benefits**

- Which messages are emailed is a setting in a table, not a set of conditions in the code.
- Each strategy handles its own duplicates.

**Trade-offs**

- The strategies are not fully independent. Email needs the saved notification, so in-app delivery must come first.
- `deliver` returns before the email is sent. `email_status` shows the result.

## Facade

**Problem:** cancelling an appointment should not involve knowing about templates, strategies, Celery, Redis and WebSocket groups.

**Implementation:** `NotificationFacade` in [facade.py](../backend/apps/notifications/facade.py). The shared instance is `notifications`.

| Method | Called by |
|---|---|
| `announce(event_type, appointment, entry)` | Booking and queue services |
| `remind(kind, appointment)` | The reminder task |
| `notifications_read(user, notification)` | The notification API |
| `documentation_changed(event_type, summary)` | The documentation agent's services |

```mermaid
classDiagram
    class BookingAndQueueServices
    class NotificationFacade {
        +announce(event_type, appointment, entry)
        +remind(kind, appointment)
        +notifications_read(user, notification)
    }
    BookingAndQueueServices --> NotificationFacade
    NotificationFacade --> NotificationFactory : chooses delivery
    NotificationFacade --> EventPublisher : publishes events
    NotificationFacade --> content : reads templates
```

A service needs one line:

```python
notifications.announce(EventType.APPOINTMENT_CANCELLED, appointment)
```

**Benefits**

- Booking and queue rules stay where they were, in their services.
- The facade is called inside the transaction, so a change and its notifications are always saved together.

**Trade-offs**

- It must be called after the change and inside the transaction. Nothing enforces that.
- It could grow into a place for unrelated logic. It must not contain booking or consultation rules.

## Adapter

**Problem:** the documentation agent needs two things from a language model: an answer in a given structure, and a choice between tools. Ollama offers them through its own requests, response objects and errors. The agent should not depend on those.

**Implementation**

| Role | Code | File |
|---|---|---|
| Target interface | `LLMAdapter`, with `generate_structured` and `choose_tool` | [adapters.py](../backend/apps/ai_assistant/adapters.py) |
| Adapter | `OllamaAdapter` | [adapters.py](../backend/apps/ai_assistant/adapters.py) |
| Adapted class | `ollama.Client` | The `ollama` package |
| Client | `DocumentationAgent` | [agent.py](../backend/apps/ai_assistant/agent.py) |

```mermaid
classDiagram
    class DocumentationAgent
    class LLMAdapter {
        <<abstract>>
        +model_name
        +generate_structured(system, prompt, schema, timeout, max_tokens)
        +choose_tool(system, prompt, tools, timeout)
    }
    class OllamaAdapter
    class OllamaClient["ollama.Client"] {
        +chat(model, messages, format, tools, options)
    }
    DocumentationAgent --> LLMAdapter
    LLMAdapter <|-- OllamaAdapter
    OllamaAdapter --> OllamaClient : translates
```

| The agent's side | Ollama's side |
|---|---|
| A Pydantic class | A JSON schema in `format`, and JSON text in the answer |
| `Tool` objects and a chosen name | Function definitions and `tool_calls` |
| `LLMUnavailable`, `LLMTimeout`, `LLMModelMissing`, `LLMInvalidResponse` | Connection errors, `httpx` timeouts, status 404 and unreadable answers |

**Benefits**

- The graph, prompts and validation contain nothing about Ollama.
- Tests replace the model with a small class that implements `LLMAdapter`, so they need no running model.
- The rule that clinical text stays on this computer is enforced in one place.

**Trade-offs**

- The interface covers only what this agent needs. Streaming and conversations are not possible.
- Prompts are still tuned for Mistral. Another model would need new prompts and new testing.
- There is only one implementation, so the abstraction pays off mainly in tests.
