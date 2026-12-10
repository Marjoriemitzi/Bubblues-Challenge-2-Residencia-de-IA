import { useState } from 'react'
import { ScrollView, StyleSheet, Text, TextInput, View } from 'react-native'
import { filtrarRegioes } from '../data/regioes'
import { colors, useTypography } from '../theme/tokens'
import { Chip } from './Primitives'

/** Busca entre as Regiões Administrativas do DF e os bairros do Plano Piloto. */
export function RegionPicker({ value, onChange }: { value: string; onChange: (region: string) => void }) {
  const type = useTypography()
  const [termo, setTermo] = useState('')
  const opcoes = filtrarRegioes(termo)

  return (
    <View style={styles.wrap}>
      <TextInput
        accessibilityLabel="Buscar região do DF"
        placeholder="Buscar região (ex.: Ceilândia, Taguatinga)"
        placeholderTextColor={colors.placeholder}
        value={termo}
        onChangeText={setTermo}
        autoCorrect={false}
        style={[styles.input, { fontSize: type.small }]}
      />
      <ScrollView style={styles.list} nestedScrollEnabled keyboardShouldPersistTaps="handled">
        <View style={styles.chips}>
          {opcoes.map((reg) => (
            <Chip key={reg} label={reg} active={value === reg} onPress={() => onChange(reg)} />
          ))}
          {opcoes.length === 0 && (
            <Text style={[styles.vazio, { fontSize: type.small }]}>Nenhuma região do DF com esse nome.</Text>
          )}
        </View>
      </ScrollView>
    </View>
  )
}

const styles = StyleSheet.create({
  wrap: { gap: 10 },
  input: {
    height: 46,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.pureWhite,
    paddingHorizontal: 14,
    color: colors.ink,
  },
  list: { maxHeight: 190 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  vazio: { color: colors.muted },
})
