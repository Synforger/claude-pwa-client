import { describe, it, expect } from 'vitest'
import { diffOf, entryCount, treeOf } from '../../../src/features/deck/proposalTree.js'
import { PROPOSAL } from './sampleYourTurn.js'

describe('treeOf', () => {
  it('lays the entries under the one way they share, each step once, in the order they were put forward', () => {
    const [goal] = treeOf(PROPOSAL.entries)
    expect([goal.level, goal.title, goal.entry]).toEqual(['goal', 'Ship Deck', null])
    const [project] = goal.children
    expect([project.level, project.title]).toEqual(['project', 'Deck core'])
    expect(project.children.map((node) => node.title)).toEqual(['Maybe a map screen', 'Tables and rules', 'Week on a phone', 'Old idea'])
    expect(project.children.every((node) => node.entry !== null)).toBe(true)
    expect(entryCount([goal])).toBe(4)
  })

  it('puts a row put forward under a row that is put forward too, when its way runs through it', () => {
    const [parent, child] = PROPOSAL.entries.slice(0, 2)
    const inside = { ...child, path: [...child.path, { id: parent.item.id, level: parent.item.level, title: parent.item.title }] }
    const [goal] = treeOf([parent, inside])
    const [asked] = goal.children[0].children
    expect(asked.entry).toBe(parent)
    expect(asked.children.map((node) => node.entry)).toEqual([inside])
  })
})

describe('diffOf', () => {
  it('names each field a change writes, in a fixed order, with the old and the new value', () => {
    expect(diffOf(PROPOSAL.entries[1])).toEqual([
      { field: 'title', from: 'Tables and rules', to: 'Tables' },
      { field: 'deadline', from: null, to: '2026-12-20' },
      { field: 'deadline_with', from: null, to: 'the client' },
    ])
  })

  it('tells a move by the titles of the parent it leaves and the parent it goes to', () => {
    expect(diffOf(PROPOSAL.entries[2])).toEqual([{ field: 'parent_id', from: 'Deck core', to: 'Deck views' }])
  })

  it('has nothing to show for a cancel, which has its reason apart, nor for a row put forward', () => {
    expect(diffOf(PROPOSAL.entries[3])).toEqual([])
    expect(diffOf(PROPOSAL.entries[0])).toEqual([])
  })
})
