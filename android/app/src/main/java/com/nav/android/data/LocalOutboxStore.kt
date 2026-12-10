package com.nav.android.data

import java.util.concurrent.ConcurrentLinkedQueue

class LocalOutboxStore {
    private val queue = ConcurrentLinkedQueue<OutboxOp>()
    private val sessionCache = mutableListOf<SessionHeader>()
    private val messageCache = mutableMapOf<String, MutableList<MessageItem>>()

    fun enqueue(op: OutboxOp) {
        queue.add(op)
    }

    fun peekAll(): List<OutboxOp> {
        return queue.toList()
    }

    fun removeAcknowledged(ids: Set<String>) {
        queue.removeIf { ids.contains(it.operationId) }
    }

    fun size(): Int = queue.size

    fun setSessions(sessions: List<SessionHeader>) {
        synchronized(sessionCache) {
            sessionCache.clear()
            sessionCache.addAll(sessions)
        }
    }

    fun getSessions(): List<SessionHeader> {
        synchronized(sessionCache) {
            return sessionCache.toList()
        }
    }

    fun setMessages(sessionId: String, messages: List<MessageItem>) {
        synchronized(messageCache) {
            messageCache[sessionId] = messages.toMutableList()
        }
    }

    fun getMessages(sessionId: String): List<MessageItem> {
        synchronized(messageCache) {
            return messageCache[sessionId]?.toList() ?: emptyList()
        }
    }

    fun appendMessage(sessionId: String, msg: MessageItem) {
        synchronized(messageCache) {
            val list = messageCache.getOrPut(sessionId) { mutableListOf() }
            list.add(msg)
        }
    }
}
